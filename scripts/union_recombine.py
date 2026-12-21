import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Cross-lineage value-set recombination.

For each puzzle, build the union U of values from the current frontier program and
alternative/historical public programs. Run the bitset deletion audit over U: find
values individually mandatory for target reachability, then take the closure of the
mandatory subset (plus any new values) and check whether the resulting value set is
strictly smaller than the current program. If so, build a register program and
validate it.
"""
import json, csv, sys, os, itertools, time, glob
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

ROOT = ROOT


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


def values_of(starts, prog):
    reg = list(starts) + [None] * (48 - len(starts))
    out = []
    for op, i, j, d in prog:
        a, b = reg[i], reg[j]
        v = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
        reg[d] = v
        out.append(v)
    return out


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


def max_removable(starts, targets, L, Vnonstart, extras):
    """Return closure (excluding starts) if it is smaller than Vnonstart and covers targets."""
    starts_set = set(starts)
    V = set(Vnonstart) | starts_set | set(extras)
    m = len(Vnonstart)
    idx = {v: i for i, v in enumerate(Vnonstart)}
    bits = {v: 1 << i for v, i in idx.items()}
    full = (1 << m) - 1
    vs = sorted(V)
    recipes = {v: [] for v in V if v not in starts_set}
    for a, b in itertools.combinations_with_replacement(vs, 2):
        for r, op, x, y in all_ops(a, b, L):
            if r in recipes and r != x and r != y:
                recipes[r].append((op, x, y))
    reach = {v: (full if v in starts_set else 0) for v in V}
    changed = True
    it = 0
    while changed and it < 1000:
        changed = False
        it += 1
        for v in V:
            if v in starts_set:
                continue
            old = reach[v]
            mask = old
            for op, a, b in recipes[v]:
                mask |= reach[a] & reach[b]
            if v in bits:
                mask &= ~bits[v]
            if mask != old:
                reach[v] = mask
                changed = True
    ok = full
    tset = set(targets)
    for t in tset:
        if t in reach:
            ok &= reach[t]
        elif t in starts_set:
            pass
        else:
            return None
    mandatory = {v for v in Vnonstart if not ((ok >> idx[v]) & 1)}
    allowed = starts_set | mandatory
    # closure from starts using allowed recipes only
    allowed_recipes = {}
    for x in allowed - starts_set:
        allowed_recipes[x] = [(op, a, b) for op, a, b in recipes[x] if a in allowed and b in allowed]
    have = set(starts_set)
    changed = True
    while changed:
        changed = False
        for x in list(allowed - have):
            for op, a, b in allowed_recipes.get(x, []):
                if a in have and b in have:
                    have.add(x)
                    changed = True
                    break
    if not tset <= have:
        return None
    out = have - starts_set
    if len(out) < m:
        return out
    return None


def collect_alt_programs():
    """Map pid -> list of alternative programs from public/historical sources."""
    alt = defaultdict(list)
    files_and_col = []
    # bank.csv
    for f in ["public/santa-2026-two-program-lineages/bank.csv"]:
        files_and_col.append((os.path.join(ROOT, f), "program"))
    for f in ["public/santa-2026-two-program-lineages/improvements.csv"]:
        files_and_col.append((os.path.join(ROOT, f), "program_after"))
    for f in ["public/santa-2026-ice-and-fire-programs/snapshots/2026-12-08a.csv",
              "public/santa-2026-ice-and-fire-programs/snapshots/2026-11-22.csv",
              "public/santa-2026-ice-and-fire-programs/snapshots/2026-11-20.csv",
              "public/santa-2026-two-program-lineages/best_programs.csv",
              "public/santa-2026-solver/frontier_programs.csv",
              "public/santa-2026-hyperwalk-programs-127988/public_baseline_125275.csv",
              "public/santa-2026-verified-frontier-programs/submission.csv"]:
        files_and_col.append((os.path.join(ROOT, f), "program"))
    for path, col in files_and_col:
        if not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    pid = r.get("id")
                    s = r.get(col)
                    if not pid or not s:
                        continue
                    try:
                        alt[pid].append(json.loads(s))
                    except Exception:
                        pass
        except Exception:
            pass
    return alt


_P = _S = _ALT = None


def _init():
    global _P, _S, _ALT
    if _P is None:
        _P, _S = load_all()
        _ALT = collect_alt_programs()


def process(pid):
    _init()
    starts, targets, L = _P[pid]
    prog = _S[pid]
    starts_set = set(starts)
    cur_vals = [v for v in dict.fromkeys(values_of(starts, prog)) if v not in starts_set]
    cur_set = set(cur_vals)
    extras = set()
    for p2 in _ALT.get(pid, []):
        for v in values_of(starts, p2):
            if v not in cur_set and v not in starts_set:
                extras.add(v)
    if not extras:
        return pid, None, 0
    # cap union to avoid explosion: keep extras that are related to cur values (1-op relation)
    if len(extras) > 600:
        cur = cur_set | starts_set
        filtered = set()
        for w in extras:
            rel = 0
            for x in cur:
                if (w + x <= L and (w + x) in cur) or (w > x and (w - x) in cur) or (x > w and (x - w) in cur) \
                        or (w * x <= L and (w * x) in cur) or (w % x == 0 and w // x in cur) or (x % w == 0 and x // w in cur):
                    rel += 1
                    if rel >= 2:
                        break
            if rel >= 2:
                filtered.add(w)
        extras = filtered
    if not extras:
        return pid, None, 0
    out = max_removable(starts, targets, L, cur_vals, extras)
    return pid, out, len(extras)


def main():
    P, S = load_all()
    ids = sorted(P)
    if len(sys.argv) > 1:
        ids = sys.argv[1:]
    from build_program import build, verify_build
    t0 = time.time()
    hits = 0
    workers = int(os.environ.get("UNION_WORKERS", "16"))
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for i, (pid, out, nextras) in enumerate(ex.map(process, ids, chunksize=2)):
            if out:
                starts, targets, L = P[pid]
                res = build(starts, out | set(starts), targets, L, attempts=100, seed=i)
                if res is not None:
                    prog2, peak = res
                    ok = verify_build(starts, out | set(starts), targets, L, prog2)
                    if ok and len(prog2) < len(S[pid]):
                        hits += 1
                        print(f"IMPROVED {pid}: {len(S[pid])} -> {len(prog2)} (peak {peak}, extras {nextras})", flush=True)
                        with open(os.path.join(ROOT, "work", "union_hits.jsonl"), "a", encoding="utf-8") as f:
                            f.write(json.dumps({"id": pid, "len": len(prog2), "program": prog2}) + "\n")
            if (i + 1) % 50 == 0:
                print(f"progress {i+1}/{len(ids)} hits={hits} elapsed={time.time()-t0:.0f}s", flush=True)
    print("DONE hits", hits, "elapsed", round(time.time() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
