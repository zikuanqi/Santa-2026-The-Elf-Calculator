import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Hidden-base group injection experiment.

For puzzles with detected absent bases B, test adding sets A = {B, small multipliers, small residues, ...}
to the frontier value set V0 and check via bitset deletion audit + closure whether the resulting
value set is strictly smaller than V0.
"""
import json, csv, sys, itertools, os, time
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


def program_written(starts, prog):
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


def audit_group(starts, targets, L, V0nonstart, A):
    """Pool = starts + V0nonstart + A. Returns closure non-start size if targets derivable, else None."""
    starts_set = set(starts)
    V = set(V0nonstart) | starts_set | set(A)
    m = len(V0nonstart)
    idx = {v: i for i, v in enumerate(V0nonstart)}
    bits = {v: 1 << i for v, i in idx.items()}
    full = (1 << m) - 1
    # recipes over full pool
    recipes = {}
    for v in V:
        if v in starts_set:
            continue
        recipes[v] = []
    for a, b in itertools.combinations_with_replacement(sorted(V), 2):
        for r, op, x, y in all_ops(a, b, L):
            if r in recipes and r != x and r != y:
                recipes[r].append((op, x, y))
    reach = {v: (full if v in starts_set else 0) for v in V}
    changed = True
    it = 0
    while changed and it < 500:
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
    for t in targets:
        if t in reach:
            ok &= reach[t]
        elif t in starts_set:
            pass
        else:
            return None
    # closure with mandatory old values + A
    mandatory = {v for v in V0nonstart if not ((ok >> idx[v]) & 1)}
    allowed = starts_set | mandatory | set(A)
    have = set(starts_set)
    changed = True
    while changed:
        changed = False
        for v in allowed - have:
            for op, a, b in recipes.get(v, []):
                if a in have and b in have:
                    have.add(v)
                    changed = True
                    break
    if not set(targets) <= have:
        return None
    return len(have - starts_set)


def process(pid):
    global _P, _S
    if _P is None:
        _P, _S = load_all()
    starts, targets, L = _P[pid]
    starts_set = set(starts)
    written = program_written(starts, _S[pid])
    V0 = sorted(set(written) - starts_set)
    V0set = set(V0) | starts_set
    m = len(V0)
    hits = []
    if m == 0:
        return pid, []
    ch = detect(starts, targets, L)
    for B, sp in ch:
        if any(k * B in V0set for k in range(1, 17)):
            continue
        if B in V0set:
            continue
        ks = {k for t, (k, r) in sp.items()}
        rs = {abs(r) for t, (k, r) in sp.items() if r != 0}
        # candidate add sets
        small = lambda x: x > 0 and x <= 1 << 20 and x not in V0set
        sets = [set([B])]
        sets.append({B} | {k for k in ks if small(k)} | {r for r in rs if small(r)})
        sets.append({B} | {k * B for k in range(2, 9) if k * B <= L and k * B not in V0set})
        seen = set()
        for A in sets:
            key = frozenset(A)
            if key in seen:
                continue
            seen.add(key)
            size = audit_group(starts, targets, L, V0, A)
            if size is not None and size < m:
                hits.append(dict(B=B, add=sorted(A), m=m, new_size=size, saved=m - size))
    return pid, hits


_P = _S = None


def main():
    P, S = load_all()
    ids = sorted(P)
    if len(sys.argv) > 1:
        ids = sys.argv[1:]
    t0 = time.time()
    allhits = []
    with ProcessPoolExecutor(max_workers=16) as ex:
        for i, (pid, hits) in enumerate(ex.map(process, ids, chunksize=2)):
            if hits:
                allhits.extend((pid, h) for h in hits)
                print("HIT", pid, hits, flush=True)
            if (i + 1) % 50 == 0:
                print("progress", i + 1, "/", len(ids), "hits", len(allhits), "elapsed", round(time.time() - t0), flush=True)
    print("DONE hits:", len(allhits), "elapsed", round(time.time() - t0, 1))
    json.dump(allhits, open(os.path.join(ROOT, "base_set_hits.json"), "w"), default=str)


if __name__ == "__main__":
    main()
