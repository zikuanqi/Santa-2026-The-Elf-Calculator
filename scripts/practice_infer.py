import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, sys, collections, math
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from base_lib import detect

DATA = os.path.join(ROOT, 'data')
rows = []
with open(f"{DATA}\\practice_puzzles.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        r["starting_values"] = json.loads(r["starting_values"])
        r["targets"] = json.loads(r["targets"])
        r["value_limit"] = int(r["value_limit"])
        rows.append(r)

fams = collections.defaultdict(list)
for r in rows:
    fams[r["family"]].append(r)

for fam in ["shared", "multiplicative"]:
    print("=" * 80, fam)
    for r in fams[fam][:3]:
        T = r["targets"]
        S = r["starting_values"]
        print("\n", r["id"], "starts", S, "nT", len(T))
        ch = detect(S, T, r["value_limit"])
        for B, sp in ch[:4]:
            print("  BASE", B, "bits", B.bit_length(), "support", len(sp))
            for t, (k, rr) in sorted(sp.items())[:8]:
                print(f"     {t} = {k}*{B} + ({rr})")
        # pairwise gcd structure
        gs = collections.Counter()
        for i in range(len(T)):
            for j in range(i + 1, len(T)):
                g = math.gcd(T[i], T[j])
                if g > 1 and g not in T:
                    gs[g] += 1
        print("  gcds (not targets):", [(g, c) for g, c in gs.most_common(5)])
        # small differences
        diffs = collections.Counter()
        for i in range(len(T)):
            for j in range(i + 1, len(T)):
                d = abs(T[i] - T[j])
                if d < (1 << 18):
                    diffs[d] += 1
        print("  common small diffs:", diffs.most_common(8))
