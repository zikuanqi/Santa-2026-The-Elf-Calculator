import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, sys, time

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


for pid in sys.argv[1:] or ["scored_0004", "scored_0008", "scored_0001"]:
    starts, targets, L = P[pid]
    V0 = values_of(starts, S[pid]) - set(starts)
    V = V0 | set(starts)
    vlist = sorted(V)
    t0 = time.time()
    cand = set()
    for i, a in enumerate(vlist):
        for b in vlist[i:]:
            s = a + b
            if s <= L:
                cand.add(s)
            d = abs(a - b)
            if d > 0:
                cand.add(d)
            p = a * b
            if p <= L:
                cand.add(p)
            if a % b == 0:
                cand.add(a // b)
            if b % a == 0:
                cand.add(b // a)
    cand -= V
    print("=" * 60)
    print(pid, "|V0|", len(V0), "raw candidates", len(cand), f"({time.time()-t0:.1f}s)")
    # helps: distinct y in V derivable from w and some x in V (x can equal w? w not in V; allow w op w)
    from collections import Counter
    hist = Counter()
    useful = []
    for w in cand:
        ys = set()
        for x in V:
            if w + x <= L and w + x in V: ys.add(w + x)
            if x + w <= L and x + w in V: ys.add(x + w)
            if w > x and w - x in V: ys.add(w - x)
            if x > w and x - w in V: ys.add(x - w)
            if w * x <= L and w * x in V: ys.add(w * x)
            if w % x == 0 and w // x in V: ys.add(w // x)
            if x % w == 0 and x // w in V: ys.add(x // w)
        if w + w <= L and w + w in V: ys.add(w + w)
        if w * w <= L and w * w in V: ys.add(w * w)
        hist[len(ys)] += 1
        if len(ys) >= 2:
            useful.append(w)
    print("helps histogram (top):", sorted(hist.items())[:6], "useful(>=2):", len(useful), "useful(>=3):", sum(1 for w in useful if True) and len([w for w in useful]))
    # need helps>=2 for dropping 2 values; print count with >=2 and >=3
    cnt2 = sum(1 for k, v in hist.items() if k >= 2 for _ in range(v))
    cnt3 = sum(1 for k, v in hist.items() if k >= 3 for _ in range(v))
    print("heps>=2:", cnt2, ">=3:", cnt3, f"({time.time()-t0:.1f}s)")
