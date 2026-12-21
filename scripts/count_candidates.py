import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, sys, itertools, time
from collections import Counter

ROOT = ROOT
sys.path.insert(0, ROOT + r"\scripts")
from base_lib import detect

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


for pid in sys.argv[1:] or ["scored_0004", "scored_0008", "scored_0001", "scored_0003"]:
    starts, targets, L = P[pid]
    prog = S[pid]
    V0 = values_of(starts, prog) - set(starts)
    V = V0 | set(starts)
    print("=" * 70)
    print(pid, "len", len(prog), "|V0|", len(V0), "targets", len(targets), "limit bits", L.bit_length())
    t0 = time.time()
    cand = set()
    vlist = sorted(V)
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
    print("raw pair candidates:", len(cand), "in", round(time.time() - t0, 1), "s")
    # relation counts with V: w derived from V and/or helps derive V:
    # count pairs (x,y) in V with x op y = w  (derivations) and (w, x) -> y in V (helps)
    cnt = Counter()
    for w in cand:
        c = 0
        for x in V:
            # w derived
            if w > x and w - x in V: c += 1
            if x <= L - w and w + x in V: c += 1
            if w % x == 0 and w // x in V: c += 1
            if x % w == 0 and x // w in V: c += 1
            if w * x <= L and w * x in V: c += 1
            # w helps derive y in V from x
            if x > w and x - w in V: c += 1
            if x <= L - w and x + w in V: c += 1
            if w % x == 0 and w // x in V: c += 1
            if x % w == 0 and x // w in V: c += 1
            if x * w <= L and x * w in V: c += 1
        cnt[w] = c
    for th in (1, 2, 3, 4):
        print(f"  candidates with relation count >= {th}:", sum(1 for c in cnt.values() if c >= th))
    # hidden bases
    ch = detect(starts, targets, L)
    print("  detected bases:", len(ch), "absent:", sum(1 for B, sp in ch if not any(k * B in V for k in range(1, 17))))
