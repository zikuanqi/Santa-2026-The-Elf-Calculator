import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Hidden-base feasibility experiment.

For each puzzle take the frontier value set V0 (with program), detect hidden bases B,
and test whether adding B to the pool makes old values individually removable
(bitset reachability / deletion test, cf. discussion 767475). If the pool can
shrink, report it and check whether the mandatory subset alone still derives
all targets by closure.
"""
import json, csv, sys, time, itertools, os, collections
from concurrent.futures import ProcessPoolExecutor

ROOT = ROOT
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from base_lib import detect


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


def program_values(starts, prog):
    reg = list(starts) + [None] * (48 - len(starts))
    vals = set()
    targets_seen = set()
    for op, i, j, d in prog:
        a, b = reg[i], reg[j]
        v = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
        reg[d] = v
        vals.add(v)
    return vals


def audit(start, targets, values):
    """values: iterable of non-start values in the pool (may include new B)."""
    values = set(values)
    pool = sorted(values | set(start))
    recipes = {x: set() for x in values}
    for a, b in itertools.combinations_with_replacement(pool, 2):
        r = a + b
        if r in values and r not in (a, b):
            recipes[r].add((a, b))
        if a > b:
            r = a - b
            if r in values and r not in (a, b):
                recipes[r].add((a, b))
        r = a * b
        if r in values and r not in (a, b):
            recipes[r].add((a, b))
        if b and a % b == 0:
            r = a // b
            if r in values and r not in (a, b):
                recipes[r].add((a, b))
    vals_sorted = sorted(values)
    bit = {x: 1 << i for i, x in enumerate(vals_sorted)}
    full = (1 << len(vals_sorted)) - 1
    reach = {x: full for x in start}
    reach.update(dict.fromkeys(vals_sorted, 0))
    # iterate to fixpoint
    changed = True
    while changed:
        changed = False
        for x, pairs in recipes.items():
            old = mask = reach[x]
            for a, b in pairs:
                ra, rb = reach.get(a), reach.get(b)
                if ra is None or rb is None:
                    continue
                mask |= ra & rb
            mask &= ~bit[x]
            if mask != old:
                reach[x] = mask
                changed = True
    ok = full
    for t in targets:
        if t in reach:
            ok &= reach[t]
        elif t in start:
            pass
        else:
            ok = 0
    forced_bits = full & ~ok
    forced = forced_bits.bit_count()
    mandatory = [v for v in vals_sorted if forced_bits & bit[v]]
    return forced, mandatory, recipes, reach, bit


def closure_ok(start, targets, values, recipes, max_iter=200):
    """Check if targets derivable using only 'values' (with given recipes restricted to values)."""
    allowed = set(start) | set(values)
    have = set(start)
    changed = True
    it = 0
    while changed and it < max_iter:
        changed = False
        it += 1
        for x in values:
            if x in have:
                continue
            for a, b in recipes.get(x, ()):
                if a in have and b in have:
                    have.add(x)
                    changed = True
                    break
    return all(t in have for t in targets)


_P = None
_S = None


def _init():
    global _P, _S
    if _P is None:
        _P, _S = load_all()


def process(pid):
    _init()
    P, S = _P, _S
    prog = S[pid]
    starts, targets, limit = P[pid]
    V0 = program_values(starts, prog) - set(starts)
    ch = detect(starts, targets, limit)
    out = []
    if not ch:
        return pid, None, []
    # test absent bases only (not any k*B for k<=16 present)
    V_all = V0 | set(starts)
    present_sets = []
    for B, sp in ch:
        if any(k * B in V_all for k in range(1, 17)):
            continue
        present_sets.append((B, sp))
    for B, sp in present_sets[:3]:
        if B in V0 or B in starts:
            continue
        newvals = V0 | {B}
        forced, mandatory, recipes, reach, bit = audit(starts, targets, newvals)
        # candidate if forced <= len(V0) - 1  (drop at least 2 old values net)
        if forced <= len(V0) - 1:
            ok_cl = closure_ok(starts, targets, mandatory, recipes)
            out.append(dict(B=B, len=len(V0), forced=forced, support=len(sp), closure=ok_cl))
    return pid, None, out


def main():
    P, S = load_all()
    items = sorted(P)
    t0 = time.time()
    res = []
    with ProcessPoolExecutor(max_workers=16) as ex:
        for i, (pid, _, out) in enumerate(ex.map(process, items, chunksize=4)):
            if out:
                res.extend([(pid, o) for o in out])
                print(pid, out, flush=True)
            if (i + 1) % 100 == 0:
                print("progress", i + 1, "candidates", len(res), round(time.time() - t0), "s", flush=True)
    print("DONE candidates:", len(res), "elapsed", round(time.time() - t0, 1))
    json.dump(res, open(os.path.join(ROOT, "base_search_candidates.json"), "w"), default=str)


if __name__ == "__main__":
    main()
