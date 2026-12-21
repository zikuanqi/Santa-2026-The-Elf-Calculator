import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Build a valid 48-register program for a given value set V (starts included).

1. Recipes for each non-start value are chosen along a minimum-depth layering
   (acyclic by construction).
2. A randomized list scheduler emits instructions: among ready values, prefer ones
   that free operands; registers are recycled on last read.
Tries several randomized schedulings; returns (program, peak) or None.
"""
import random
import itertools


def recipes_for(values, limit):
    vs = sorted(values)
    vset = set(vs)
    rec = {v: [] for v in vs}
    for a, b in itertools.combinations_with_replacement(vs, 2):
        cands = []
        s = a + b
        if s <= limit:
            cands.append(("+", a, b, s))
        if a > b:
            cands.append(("-", a, b, a - b))
        elif b > a:
            cands.append(("-", b, a, b - a))
        p = a * b
        if p <= limit:
            cands.append(("*", a, b, p))
        if b and a % b == 0:
            cands.append(("/", a, b, a // b))
        if a and b % a == 0:
            cands.append(("/", b, a, b // a))
        for op, x, y, r in cands:
            if r in vset and r != x and r != y:
                rec[r].append((op, x, y))
    for v in rec:
        rec[v] = list(dict.fromkeys(rec[v]))
    return rec


def choose_recipes(starts, nonstart, rec, rng):
    """Return chosen recipes via a minimum-depth layering; randomized among ties."""
    level = {s: 0 for s in starts}
    chosen = {}
    pending = set(nonstart)
    while pending:
        best_by_v = {}
        for v in pending:
            best = None
            for (op, a, b) in rec[v]:
                if a in level and b in level:
                    lv = 1 + max(level[a], level[b])
                    score = (lv, uses_estimate(level, a, b), rng.random())
                    if best is None or score < best[0]:
                        best = (score, op, a, b, lv)
            if best is not None:
                best_by_v[v] = best
        if not best_by_v:
            return None
        # assign all values that can be derived at the minimum new level
        minlv = min(b[4] for b in best_by_v.values())
        for v, (score, op, a, b, lv) in best_by_v.items():
            if lv == minlv:
                chosen[v] = (op, a, b)
                level[v] = lv
                pending.discard(v)
    return chosen


def uses_estimate(level, a, b):
    return max(level.get(a, 0), level.get(b, 0))


def allocate(starts, order, chosen, registers=48, rng=None):
    """order: list of non-start values in derivation order. Returns (prog, peak) or None."""
    uses = {}
    for v in order:
        op, a, b = chosen[v]
        uses[a] = uses.get(a, 0) + 1
        if b != a:
            uses[b] = uses.get(b, 0) + 1
    reg_of = {}
    free = list(range(registers - 1, -1, -1))
    for i, s in enumerate(starts):
        reg_of[s] = i
        free.remove(i)
    prog = []
    peak = len(reg_of)
    for v in order:
        op, a, b = chosen[v]
        ra, rb = reg_of.get(a), reg_of.get(b)
        if ra is None or rb is None:
            return None
        last_a = uses.get(a, 0) == 1
        last_b = uses.get(b, 0) == 1
        if last_a and (a == b or last_b):
            d = ra
            if b != a:
                free.append(rb)
        elif last_b:
            d = rb
        else:
            if not free:
                return None
            d = free.pop()
        # remove dying operands (not the destination)
        for x, rx in ((a, ra), (b, rb)):
            if uses.get(x, 0) == 1 and rx != d:
                if reg_of.get(x) == rx:
                    reg_of.pop(x)
        if last_a and ra == d:
            reg_of.pop(a, None)
        if last_b and rb == d and b != a:
            reg_of.pop(b, None)
        uses[a] = uses.get(a, 0) - 1
        if b != a:
            uses[b] = uses.get(b, 0) - 1
        prog.append([op, ra, rb, d])
        # value v is now in register d
        if uses.get(v, 0) > 0:
            reg_of[v] = d
            peak = max(peak, len(reg_of))
        else:
            free.append(d)
    return prog, peak


def build(starts, values, targets, limit, registers=48, attempts=300, seed=0):
    rng = random.Random(seed)
    starts = list(starts)
    V = set(values) | set(starts)
    targets = set(targets)
    if not targets <= V:
        return None
    rec = recipes_for(V, limit)
    nonstart = [v for v in V if v not in set(starts)]
    if any(not rec[v] for v in nonstart):
        return None
    for attempt in range(attempts):
        chosen = choose_recipes(starts, nonstart, rec, rng)
        if chosen is None:
            return None
        # topologically ordered by layer, randomized within layers
        level = {s: 0 for s in starts}
        for v in sorted(nonstart, key=lambda x: 0):
            pass
        # compute levels from chosen recursively
        def depth(x, memo):
            if x in starts:
                return 0
            if x in memo:
                return memo[x]
            op, a, b = chosen[x]
            d = 1 + max(depth(a, memo), depth(b, memo))
            memo[x] = d
            return d
        memo = {}
        items = [(depth(v, memo), rng.random(), v) for v in nonstart]
        items.sort()
        order = [v for _, _, v in items]
        res = allocate(starts, order, chosen, registers, rng)
        if res is not None:
            prog, peak = res
            return prog, peak
    return None


def verify_build(starts, values, targets, limit, prog, registers=48):
    reg = list(starts) + [None] * (registers - len(starts))
    produced = set(starts)
    for ins in prog:
        op, i, j, d = ins
        a, b = reg[i], reg[j]
        if a is None or b is None:
            return False
        if op == "+":
            r = a + b
        elif op == "-":
            if a <= b:
                return False
            r = a - b
        elif op == "*":
            r = a * b
        else:
            if a % b:
                return False
            r = a // b
        if r <= 0 or r > limit:
            return False
        reg[d] = r
        produced.add(r)
    return all(t in produced for t in targets)


if __name__ == "__main__":
    import json, csv, sys
    ROOT = ROOT
    P = {}
    with open(ROOT + r"\data\puzzles.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            P[r["id"]] = (json.loads(r["starting_values"]), json.loads(r["targets"]), int(r["value_limit"]))
    S = {}
    with open(ROOT + r"\submission_merge.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            S[r["id"]] = json.loads(r["program"])
    pid = sys.argv[1] if len(sys.argv) > 1 else "scored_0004"
    s, t, L = P[pid]
    reg = list(s) + [None] * (48 - len(s))
    vals = set(s)
    for op, i, j, d in S[pid]:
        a, b = reg[i], reg[j]
        r = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
        reg[d] = r
        vals.add(r)
    res = build(s, vals, t, L, attempts=100, seed=1)
    print(pid, "values", len(vals), "build:", None if res is None else (len(res[0]), res[1]), "orig", len(S[pid]))
    if res:
        print("verify:", verify_build(s, vals, t, L, res[0]))
