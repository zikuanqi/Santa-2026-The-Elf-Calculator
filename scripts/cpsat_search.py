import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""CP-SAT value-set search over an expanded candidate universe.

Universe U = V0 (frontier value set) + C (single-op candidates from V0 with >=2
non-trivial helps) + hidden-base candidates.
Minimize number of computed values with acyclicity via rank variables, warm-started
from the frontier program. Any solution with fewer values is converted to a register
program via build_program.build and validated before acceptance.
"""
import json, csv, sys, os, itertools, time, random
from collections import defaultdict

ROOT = ROOT
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from build_program import build, verify_build
from base_lib import detect

from ortools.sat.python import cp_model


def load_all():
    P = {}
    with open(os.path.join(ROOT, "data", "puzzles.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            P[r["id"]] = (json.loads(r["starting_values"]), json.loads(r["targets"]), int(r["value_limit"]))
    S = {}
    with open(os.path.join(ROOT, "submission_merge.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            S[r["id"]] = json.loads(r["program"])
    return P, S


def all_ops(a, b, L):
    out = []
    if a + b <= L:
        out.append((a + b, "+", a, b))
    if a > b:
        out.append((a - b, "-", a, b))
    elif b > a:
        out.append((b - a, "-", b, a))
    if a * b <= L:
        out.append((a * b, "*", a, b))
    if b and a % b == 0:
        out.append((a // b, "/", a, b))
    if a and b % a == 0:
        out.append((b // a, "/", b, a))
    return out


def replay_info(starts, prog):
    reg = list(starts) + [None] * (48 - len(starts))
    written = []
    recipes = []  # (op, a_value, b_value, result_value)
    for op, i, j, d in prog:
        a, b = reg[i], reg[j]
        v = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
        reg[d] = v
        written.append(v)
        recipes.append((op, a, b, v))
    return written, recipes


def universe(starts, targets, L, prog):
    starts_set = set(starts)
    written, cur_recipes = replay_info(starts, prog)
    nonstart = list(dict.fromkeys(v for v in written if v not in starts_set))
    V0set = set(nonstart)
    V = V0set | starts_set
    vs = sorted(V)
    # derivations of new values and old-old recipes skipped (all old values mandatory)
    deriv = defaultdict(set)
    for a, b in itertools.combinations_with_replacement(vs, 2):
        for r, op, x, y in all_ops(a, b, L):
            if r not in V and r not in starts_set:
                deriv[r].add((op, x, y))
    # nontrivial helps per candidate
    C = set()
    for w, dset in deriv.items():
        dpairs = {frozenset((x, y)) for _, x, y in dset}
        helps = 0
        for x in V:
            for r, op, a, b in all_ops(w, x, L):
                if r in V0set and frozenset((x, r)) not in dpairs:
                    helps += 1
            for r, op, a, b in all_ops(x, w, L):
                if r in V0set and frozenset((x, r)) not in dpairs:
                    helps += 1
        if w + w <= L:
            for r, op, a, b in all_ops(w, w, L):
                if r in V0set and frozenset((w, r)) not in dpairs:
                    helps += 1
        if helps >= 2:
            C.add(w)
    # hidden bases (optional)
    try:
        ch = detect(starts, targets, L)
        for B, sp in ch:
            if B not in V and B not in C and B < L:
                C.add(B)
    except Exception:
        pass
    # recipes
    recipes = []
    for op, a, b, v in cur_recipes:
        recipes.append((op, a, b, v))
    U = V | C
    ulist = sorted(U)
    # recipes involving at least one C operand for any result in U
    for a, b in itertools.combinations_with_replacement(ulist, 2):
        if a not in C and b not in C:
            continue
        for r, op, x, y in all_ops(a, b, L):
            if (r in V0set) or (r in C):
                if r != x and r != y:
                    recipes.append((op, x, y, r))
    # derivations of C from V0 pairs
    for w in C:
        for op, x, y in deriv.get(w, ()):
            recipes.append((op, x, y, w))
    # dedupe
    recipes = list(dict.fromkeys(recipes))
    return nonstart, C, V0set, recipes, cur_recipes


def solve(pid, starts, targets, L, prog, secs, workers=1, seed=1, verbose=False):
    t0 = time.time()
    nonstart, C, V0set, recipes, cur_recipes = universe(starts, targets, L, prog)
    m = len(nonstart)
    U = V0set | C | set(starts)
    model = cp_model.CpModel()
    x = {}
    for v in V0set | C:
        x[v] = model.NewBoolVar(f"x_{len(x)}")
    # targets must be present
    for t in targets:
        if t not in set(starts):
            if t not in x:
                return None
            model.Add(x[t] == 1)
    # recipe vars
    y = []
    by_out = defaultdict(list)
    for idx, (op, a, b, v) in enumerate(recipes):
        yv = model.NewBoolVar(f"y{idx}")
        y.append(yv)
        by_out[v].append(yv)
        if v in x:
            model.Add(yv <= x[v])
        if a not in set(starts) and a in x:
            model.Add(yv <= x[a])
        if b not in set(starts) and b in x:
            model.Add(yv <= x[b])
    for v in V0set | C:
        model.Add(sum(by_out[v]) >= x[v])
    # rank variables
    rank = {}
    for v in U:
        if v in set(starts):
            continue
        rank[v] = model.NewIntVar(0, len(U), f"r_{len(rank)}")
    M = len(U) + 1
    for idx, (op, a, b, v) in enumerate(recipes):
        if v in C or v in V0set:
            if a in rank:
                model.Add(rank[v] >= rank[a] + 1 - M * (1 - y[idx]))
            if b in rank and b != a:
                model.Add(rank[v] >= rank[b] + 1 - M * (1 - y[idx]))
    # strictly shorter
    model.Add(sum(x.values()) <= m - 1)
    model.Minimize(sum(x.values()))
    # hints: current program
    cur_set = set()
    for op, a, b, v in cur_recipes:
        cur_set.add((v, op, a, b))
    for v in V0set:
        model.AddHint(x[v], 1)
    for v in C:
        model.AddHint(x[v], 0)
    for idx, (op, a, b, v) in enumerate(recipes):
        model.AddHint(y[idx], 1 if (v, op, a, b) in cur_set else 0)
    # rank hint: order of first appearance in current program
    written, _ = replay_info(starts, prog)
    order = {}
    k = 0
    for v in starts:
        order[v] = 0
    for i, v in enumerate(written, 1):
        order.setdefault(v, i)
    for v, rv in rank.items():
        model.AddHint(rv, min(order.get(v, len(U)), len(U)))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = secs
    solver.parameters.num_search_workers = workers
    solver.parameters.random_seed = seed
    solver.parameters.log_search_progress = False
    status = solver.Solve(model)
    res = None
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        chosen = {v for v in V0set | C if solver.Value(x[v]) == 1}
        newrec = [(op, a, b, v) for idx, (op, a, b, v) in enumerate(recipes) if solver.Value(y[idx]) == 1]
        res = dict(status=solver.StatusName(status), obj=solver.ObjectiveValue(), m=m,
                   chosen=chosen, recipes=newrec, elapsed=time.time() - t0,
                   num_candidates=len(C), num_recipes=len(recipes))
    return res


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--secs", type=float, default=15)
    ap.add_argument("--ids", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", default="work/cpsat_best.csv")
    ap.add_argument("--log", default="work/cpsat_log.csv")
    a = ap.parse_args()
    P, S = load_all()
    ids = sorted(P)
    if a.ids:
        sel = {l.strip() for l in open(os.path.join(ROOT, a.ids)) if l.strip()}
        ids = [i for i in ids if i in sel]
    if a.limit:
        ids = ids[: a.limit]
    out = os.path.join(ROOT, a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if not os.path.exists(out):
        import shutil
        shutil.copyfile(os.path.join(ROOT, "submission_merge.csv"), out)
    with open(out, encoding="utf-8") as f:
        best = {r["id"]: json.loads(r["program"]) for r in csv.DictReader(f)}
    t0 = time.time()
    hits = 0
    for n, pid in enumerate(ids):
        starts, targets, L = P[pid]
        res = solve(pid, starts, targets, L, best[pid], a.secs, a.workers, seed=n + 1)
        if res is not None:
            Vp = set(res["chosen"])
            prog2 = build(starts, Vp | set(starts), targets, L, attempts=150, seed=n)
            if prog2 is not None:
                prog2, peak = prog2
                if len(prog2) < len(best[pid]) and verify_build(starts, Vp | set(starts), targets, L, prog2):
                    best[pid] = prog2
                    hits += 1
                    with open(out, "w", encoding="utf-8", newline="") as f:
                        w = csv.writer(f)
                        w.writerow(["id", "program"])
                        for k in sorted(best):
                            w.writerow([k, json.dumps(best[k], separators=(",", ":"))])
                    print(f"IMPROVED {pid}: {res['m']} -> {len(prog2)} (status {res['status']}, obj {res['obj']}, "
                          f"C={res['num_candidates']} R={res['num_recipes']}, {res['elapsed']:.1f}s)", flush=True)
        if (n + 1) % 10 == 0:
            print(f"{n+1}/{len(ids)} hits={hits} elapsed={time.time()-t0:.0f}s", flush=True)
    print("DONE hits", hits, "elapsed", round(time.time() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
