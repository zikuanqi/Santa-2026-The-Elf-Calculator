import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, sys, time
from collections import defaultdict

ROOT = ROOT
P = {}
with open(ROOT + r"\data\puzzles.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        P[r["id"]] = (json.loads(r["starting_values"]), json.loads(r["targets"]), int(r["value_limit"]))
S = {}
with open(ROOT + r"\submission_merge.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        S[r["id"]] = json.loads(r["program"])


def values_of(starts, prog):
    reg = list(starts) + [None] * (48 - len(starts))
    vals = set()
    for op, i, j, d in prog:
        a, b = reg[i], reg[j]
        v = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
        reg[d] = v
        vals.add(v)
    return vals


def nontrivial_for(pid):
    starts, targets, L = P[pid]
    V0 = values_of(starts, S[pid]) - set(starts)
    V = V0 | set(starts)
    vs = set(V)
    # derivations of each candidate w: map w -> set of frozenset operands (unordered)
    deriv = defaultdict(set)
    vlist = sorted(V)
    for i, a in enumerate(vlist):
        for b in vlist[i:]:
            for r in (a + b, a - b, a * b, (a // b if a % b == 0 else -1), (b // a if b % a == 0 else -1)):
                if r is not None and r > 0 and r <= L and r not in vs:
                    deriv[r].add((a, b))
    # helps of w: pairs (y, x) with y in V0 derivable from w and x
    counts = defaultdict(int)
    for w in deriv:
        helps = set()
        for x in V:
            if w + x <= L and w + x in vs:
                helps.add((w + x, x))
            if x + w <= L and x + w in vs:
                helps.add((x + w, x))
            if w > x and w - x in vs:
                helps.add((w - x, x))
            if x > w and x - w in vs:
                helps.add((x - w, x))
            if w * x <= L and w * x in vs:
                helps.add((w * x, x))
            if w % x == 0 and w // x in vs:
                helps.add((w // x, x))
            if x % w == 0 and x // w in vs:
                helps.add((x // w, x))
        for y, x in helps:
            # trivial if x is an operand in some derivation pair of w and y the other operand
            trivial = any((x == a and y == b) or (x == b and y == a) for a, b in deriv[w])
            if not trivial:
                counts[w] += 1
    return V0, deriv, counts


for pid in sys.argv[1:] or ["scored_0004", "scored_0008", "scored_0001"]:
    t0 = time.time()
    V0, deriv, counts = nontrivial_for(pid)
    dist = defaultdict(int)
    for w, c in counts.items():
        dist[min(c, 5)] += 1
    print(pid, "|V0|", len(V0), "candidates", len(deriv), "nontrivial-help distribution", dict(sorted(dist.items())), "time", round(time.time() - t0, 1))
