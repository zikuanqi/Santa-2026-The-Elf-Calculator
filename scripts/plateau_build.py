import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, sys, itertools, os, random
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from build_program import recipes_for, build, verify_build

ROOT = ROOT


def all_ops(a, b, L):
    out = []
    if a + b <= L:
        out.append(("+", a, b, a + b))
    if a > b:
        out.append(("-", a, b, a - b))
    elif b > a:
        out.append(("-", b, a, b - a))
    if a * b <= L:
        out.append(("*", a, b, a * b))
    if b and a % b == 0:
        out.append(("/", a, b, a // b))
    if a and b % a == 0:
        out.append(("/", b, a, b // a))
    return out


def plateau_values(starts, targets, L, prog, w):
    starts_set = set(starts)
    reg = list(starts) + [None] * (48 - len(starts))
    written = []
    for op, i, j, d in prog:
        a, b = reg[i], reg[j]
        v = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
        reg[d] = v
        written.append(v)
    nonstart = [v for v in dict.fromkeys(written) if v not in starts_set]
    V = set(written) | starts_set
    m = len(nonstart)
    idx = {v: i for i, v in enumerate(nonstart)}
    full = (1 << m) - 1
    # old recipes
    rec = {v: [] for v in nonstart}
    for a, b in itertools.combinations_with_replacement(sorted(V), 2):
        for op, x, y, r in all_ops(a, b, L):
            if r in rec and r != x and r != y:
                rec[r].append((op, x, y))
    # derivations of w
    deriv = []
    for a, b in itertools.combinations_with_replacement(sorted(V), 2):
        for op, x, y, r in all_ops(a, b, L):
            if r == w:
                deriv.append((op, x, y))
    if not deriv:
        return None
    deriv_pairs = {frozenset((x, y)) for _, x, y in deriv}
    # helps
    helps = []
    for x in V:
        for op, a, b, y in all_ops(w, x, L):
            if y in idx and frozenset((x, y)) not in deriv_pairs:
                helps.append((op, a, b, y))
    for op, a, b, y in all_ops(w, w, L):
        if y in idx and frozenset((w, y)) not in deriv_pairs:
            helps.append((op, a, b, y))
    # audit recipes: per value list of (op,a,b)
    allrec = {v: list(pairs) for v, pairs in rec.items()}
    for op, a, b, y in helps:
        allrec[y].append((op, a, b))
    wrec = deriv
    bits = {v: 1 << i for i, v in enumerate(nonstart)}
    reach = {v: 0 for v in nonstart}
    for s in starts_set:
        reach[s] = full
    reach[w] = 0
    changed = True
    while changed:
        changed = False
        mask = 0
        for op, a, b in wrec:
            mask |= reach.get(a, full) & reach.get(b, full)
        if mask != reach[w]:
            reach[w] = mask
            changed = True
        for x in nonstart:
            old = reach[x]
            mask = old
            for op, a, b in allrec[x]:
                mask |= reach.get(a, full) & reach.get(b, full)
            mask &= ~bits[x]
            if mask != old:
                reach[x] = mask
                changed = True
    ok = full
    tset = set(targets)
    for t in tset:
        if t in reach:
            ok &= reach[t]
        elif t in starts_set:
            pass
        else:
            ok = 0
    mandatory = [v for i, v in enumerate(nonstart) if not ((ok >> i) & 1)]
    allowed = set(mandatory) | starts_set | {w}
    # restricted closure
    rec2 = {}
    for x in mandatory + [w]:
        src = allrec.get(x, []) if x != w else wrec
        rec2[x] = [(op, a, b) for op, a, b in src if a in allowed and b in allowed]
    have = set(starts_set)
    changed = True
    while changed:
        changed = False
        for x in mandatory + [w]:
            if x in have:
                continue
            for op, a, b in rec2.get(x, []):
                if a in have and b in have:
                    have.add(x)
                    changed = True
                    break
    if not tset <= have:
        return None
    return have - starts_set


def load():
    P, S = {}, {}
    with open(os.path.join(ROOT, "data", "puzzles.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            P[r["id"]] = (json.loads(r["starting_values"]), json.loads(r["targets"]), int(r["value_limit"]))
    with open(os.path.join(ROOT, "submission_merge.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            S[r["id"]] = json.loads(r["program"])
    return P, S


if __name__ == "__main__":
    # args: pid w
    P, S = load()
    pid, w = sys.argv[1], int(sys.argv[2])
    starts, targets, L = P[pid]
    Vp = plateau_values(starts, targets, L, S[pid], w)
    if Vp is None:
        print("no plateau set"); sys.exit(0)
    print(pid, "w", w, "plateau values", len(Vp) + len(starts), "orig len", len(S[pid]))
    res = build(starts, Vp | set(starts), targets, L, attempts=300, seed=7)
    if res is None:
        print("build failed"); sys.exit(0)
    prog, peak = res
    print("built len", len(prog), "peak", peak, "verify", verify_build(starts, Vp | set(starts), targets, L, prog))
    json.dump(prog, open(os.path.join(ROOT, "work", f"plateau_{pid}.json"), "w"))
