import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""CP-SAT value-set search v2.

Universe U = V0 + C, where C is the top-K single-op pair results of V0 ranked by
number of pair relations plus hidden bases. Recipes: current recipes + all recipes
with at least one C operand for outputs in U (excluding C x C pairs except squares).
Acyclicity via ranks. Minimize number of computed values with bound m-1.
"""
import json, csv, sys, os, itertools, time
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
    recipes = []
    for op, i, j, d in prog:
        a, b = reg[i], reg[j]
        v = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
        reg[d] = v
        written.append(v)
        recipes.append((op, a, b, v))
    return written, recipes


def universe(starts, targets, L, prog, K=250):
    starts_set = set(starts)
    written, cur_recipes = replay_info(starts, prog)
    nonstart = list(dict.fromkeys(v for v in written if v not in starts_set))
    V0set = set(nonstart)
    V = V0set | starts_set
    vs = sorted(V)
    rel = defaultdict(int)
    deriv_map = defaultdict(list)
    for a, b in itertools.combinations_with_replacement(vs, 2):
        for r, op, x, y in all_ops(a, b, L):
            if r not in V and r not in starts_set:
                rel[r] += 1
                deriv_map[r].append((op, x, y))
    C = set(w for w, c in sorted(rel.items(), key=lambda kv: -kv[1])[:K])
    # special single-op helpers
    for w, c in rel.items():
        if 2 * w <= L and (2 * w) in V0set and w * w <= L and (w * w) in V0set:
            C.add(w)
    try:
        for B, sp in detect(starts, targets, L):
            if B not in V and B < L:
                C.add(B)
    except Exception:
        pass
    U = sorted(V | C)
    Uset = set(U)
    recipes = list(cur_recipes)
    # pairs with at least one C operand and at least one V operand, plus squares of C
    for c in C:
        for v in vs:
            for r, op, x, y in all_ops(c, v, L):
                if r in Uset and r != x and r != y and (r in V0set or r in C):
                    recipes.append((op, x, y, r))
        for r, op, x, y in all_ops(c, c, L):
            if r in Uset and r != x and r != y and (r in V0set or r in C):
                recipes.append((op, x, y, r))
    # derivations of C from V0 pairs
    for w in C:
        for op, x, y in deriv_map.get(w, ()):
            if w != x and w != y:
                recipes.append((op, x, y, w))
    recipes = list(dict.fromkeys(recipes))
    return nonstart, C, V0set, recipes, cur_recipes


def solve(pid, starts, targets, L, prog, secs, workers=1, seed=1, hard_bound=True, K=250):
    t0 = time.time()
    nonstart, C, V0set, recipes, cur_recipes = universe(starts, targets, L, prog, K=K)
    m = len(nonstart)
    U = V0set | C | set(starts)
    model = cp_model.CpModel()
    x = {v: model.NewBoolVar(f"x{i}") for i, v in enumerate(sorted(V0set | C))}
    for t in targets:
        if t not in set(starts):
            if t not in x:
                return None
            model.Add(x[t] == 1)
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
    rank = {}
    for v in sorted(U):
        if v in set(starts):
            continue
        rank[v] = model.NewIntVar(0, len(U), f"r{len(rank)}")
    M = len(U) + 1
    for idx, (op, a, b, v) in enumerate(recipes):
        if v in V0set or v in C:
            if a in rank:
                model.Add(rank[v] >= rank[a] + 1 - M * (1 - y[idx]))
            if b in rank and b != a:
                model.Add(rank[v] >= rank[b] + 1 - M * (1 - y[idx]))
    if hard_bound:
        model.Add(sum(x.values()) <= m - 1)
    model.Minimize(sum(x.values()))
    # hints
    cur_set = set(cur_recipes)
    for v in V0set:
        model.AddHint(x[v], 1)
    for v in C:
        model.AddHint(x[v], 0)
    for idx, (op, a, b, v) in enumerate(recipes):
        model.AddHint(y[idx], 1 if (op, a, b, v) in cur_set else 0)
    order = {v: 0 for v in starts}
    for i, v in enumerate(written_order(starts, prog), 1):
        order.setdefault(v, i)
    for v, rv in rank.items():
        model.AddHint(rv, min(order.get(v, len(U)), len(U)))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = secs
    solver.parameters.num_search_workers = workers
    solver.parameters.random_seed = seed
    status = solver.Solve(model)
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        chosen = {v for v in V0set | C if solver.Value(x[v]) == 1}
        return dict(status=solver.StatusName(status), obj=solver.ObjectiveValue(), m=m,
                    chosen=chosen, elapsed=time.time() - t0, C=len(C), R=len(recipes),
                    build_time=0.0)
    return dict(status=solver.StatusName(status), m=m, elapsed=time.time() - t0,
                C=len(C), R=len(recipes))


def written_order(starts, prog):
    reg = list(starts) + [None] * (48 - len(starts))
    out = []
    for op, i, j, d in prog:
        a, b = reg[i], reg[j]
        v = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
        reg[d] = v
        out.append(v)
    return out


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--secs", type=float, default=15)
    ap.add_argument("--ids", default="")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--K", type=int, default=250)
    a = ap.parse_args()
    P, S = load_all()
    ids = sorted(P)
    if a.ids:
        sel = {l.strip() for l in open(os.path.join(ROOT, a.ids)) if l.strip()}
        ids = [i for i in ids if i in sel]
    for n, pid in enumerate(ids):
        starts, targets, L = P[pid]
        res = solve(pid, starts, targets, L, S[pid], a.secs, a.workers, n + 1, K=a.K)
        if res is None:
            print(pid, "no model", flush=True)
            continue
        if "chosen" in res:
            Vp = set(res["chosen"])
            b = build(starts, Vp | set(starts), targets, L, attempts=100, seed=n)
            if b is not None:
                prog2, peak = b
                ok = verify_build(starts, Vp | set(starts), targets, L, prog2)
                print(f"{pid}: FOUND obj={res['obj']} m={res['m']} build_len={len(prog2)} peak={peak} verify={ok} "
                      f"C={res['C']} R={res['R']} t={res['elapsed']:.1f}s", flush=True)
            else:
                print(f"{pid}: FOUND obj={res['obj']} m={res['m']} but build failed C={res['C']} R={res['R']} t={res['elapsed']:.1f}s", flush=True)
        else:
            print(f"{pid}: status={res['status']} C={res['C']} R={res['R']} t={res['elapsed']:.1f}s", flush=True)


if __name__ == "__main__":
    main()
