import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Search for value-set improvements of the form: add one new value w, remove >=2 old values.

For each puzzle, take the frontier value set V0. Generate candidate w's that are
single-op results of pairs in V0 and give non-trivial one-step help to >=2 values
of V0. For each such w run a bitset 'deletion audit' on V0 + {w}: compute for every
old value whether all targets remain derivable when it is forbidden. If the number
of mandatory values is <= |V0|-1, verify that the mandatory subset (plus w if useful)
derives all targets by closure and report the resulting value-set size.
"""
import json, csv, sys, itertools, time, os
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


def program_values(starts, prog):
    reg = list(starts) + [None] * (48 - len(starts))
    vals = []
    for op, i, j, d in prog:
        a, b = reg[i], reg[j]
        v = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
        reg[d] = v
        vals.append(v)
    return vals


def results(a, b, L):
    out = []
    s = a + b
    if s <= L:
        out.append(s)
    if a > b:
        out.append(a - b)
    elif b > a:
        out.append(b - a)
    p = a * b
    if p <= L:
        out.append(p)
    if b and a % b == 0:
        out.append(a // b)
    if a and b % a == 0:
        out.append(b // a)
    return out


def analyze_puzzle(args):
    pid, starts, targets, L, prog = args
    V0list = program_values(starts, prog)
    V0 = set(V0list)
    nonstart = sorted(v for v in set(V0list) if v not in set(starts))
    idx = {v: i for i, v in enumerate(nonstart)}
    m = len(nonstart)
    full = (1 << m) - 1
    starts_set = set(starts)
    tset = set(targets)
    pool = sorted(set(V0list) | starts_set)

    # old recipes among the original pool (output value in nonstart)
    recipes = {v: set() for v in nonstart}
    for a, b in itertools.combinations_with_replacement(pool, 2):
        for r in results(a, b, L):
            if r in recipes and r != a and r != b:
                recipes[r].add((a, b))

    # candidates: derivable by one op from pool, not in pool; collect derivations
    deriv = defaultdict(set)
    for a, b in itertools.combinations_with_replacement(pool, 2):
        for r in results(a, b, L):
            if r not in V0 and r not in starts_set:
                deriv[r].add((a, b))

    # nontrivial helps
    Vset = set(V0) | starts_set
    hits = []
    tested = 0
    for w, dset in deriv.items():
        helps = set()
        for x in Vset:
            for y in results(w, x, L):
                if y in V0:
                    helps.add((y, x))
            if w + w <= L and (w + w) in V0:
                helps.add((w + w, w))
            if w * w <= L and (w * w) in V0:
                helps.add((w * w, w))
        nontrivial = set()
        for (y, x) in helps:
            if not any((x == a and y == b) or (x == b and y == a) for a, b in dset):
                nontrivial.add((y, x))
        if len(nontrivial) < 2:
            continue
        tested += 1
        # build recipes for w and new helps
        rec_new = {}
        for y, x in nontrivial:
            rec_new.setdefault(y, set()).add((w, x))
        # audit
        bits = {v: 1 << i for i, v in enumerate(nonstart)}
        reach = {v: 0 for v in nonstart}
        for s in starts_set:
            reach[s] = full
        reach[w] = 0
        # all recipes
        allrec = {v: list(pairs) for v, pairs in recipes.items()}
        for y, pairs in rec_new.items():
            allrec[y].extend(pairs)
        wrec = list(dset)
        changed = True
        while changed:
            changed = False
            # w reach
            mask = 0
            for a, b in wrec:
                mask |= reach.get(a, full) & reach.get(b, full)
            if mask != reach[w]:
                reach[w] = mask
                changed = True
            for x in nonstart:
                old = reach[x]
                mask = old
                for a, b in allrec[x]:
                    mask |= reach.get(a, full) & reach.get(b, full)
                mask &= ~bits[x]
                if mask != old:
                    reach[x] = mask
                    changed = True
        ok = full
        for t in tset:
            if t in reach:
                ok &= reach[t]
            elif t in starts_set:
                pass
            else:
                ok = 0
        forced = m - ok.bit_count()
        if forced <= m - 1:
            # mandatory set
            mandatory = [v for i, v in enumerate(nonstart) if not ((ok >> i) & 1)]
            # closure with mandatory + w + starts
            allowed = set(mandatory) | starts_set | {w}
            have = set(starts_set)
            # recipes restricted to allowed
            rec2 = {}
            for x in mandatory:
                rec2[x] = [(a, b) for a, b in allrec[x] if a in allowed and b in allowed]
            rec2[w] = [(a, b) for a, b in wrec if a in allowed and b in allowed]
            changed = True
            while changed:
                changed = False
                for x in mandatory + [w]:
                    if x in have:
                        continue
                    for a, b in rec2.get(x, []):
                        if a in have and b in have:
                            have.add(x)
                            changed = True
                            break
            if all(t in have for t in tset):
                size = len([v for v in have - starts_set])
                hits.append(dict(w=w, m=m, forced=forced, closure_size=size, have_w=(w in have)))
    return pid, m, tested, hits


_P = _S = None


def _init():
    global _P, _S
    if _P is None:
        _P, _S = load_all()


def process(pid):
    _init()
    starts, targets, L = _P[pid]
    prog = _S[pid]
    return analyze_puzzle((pid, starts, targets, L, prog))


def main():
    P, S = load_all()
    ids = sorted(P)
    if len(sys.argv) > 1:
        ids = sys.argv[1:]
    t0 = time.time()
    allhits = []
    with ProcessPoolExecutor(max_workers=16) as ex:
        for i, (pid, m, tested, hits) in enumerate(ex.map(process, ids, chunksize=2)):
            if hits:
                allhits.extend((pid, h) for h in hits)
                print("HIT", pid, hits, flush=True)
            if (i + 1) % 20 == 0:
                print("progress", i + 1, "/", len(ids), "tested-cands", "hits", len(allhits),
                      "elapsed", round(time.time() - t0), flush=True)
    print("DONE hits:", len(allhits), "elapsed", round(time.time() - t0, 1))
    json.dump(allhits, open(os.path.join(ROOT, "oneadd_hits.json"), "w"), default=str)


if __name__ == "__main__":
    main()
