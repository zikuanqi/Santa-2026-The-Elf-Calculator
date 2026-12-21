import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, math, collections, sys
from itertools import combinations

DATA = os.path.join(ROOT, 'data')
rows = []
with open(f"{DATA}\\practice_puzzles.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        r["starting_values"] = json.loads(r["starting_values"])
        r["targets"] = json.loads(r["targets"])
        r["value_limit"] = int(r["value_limit"])
        rows.append(r)

by_family = collections.defaultdict(list)
for r in rows:
    by_family[r["family"]].append(r)

for fam in ["tiny", "multiplicative", "shared", "independent", "mixed"]:
    print("\n" + "=" * 90)
    print("FAMILY", fam, "n=", len(by_family[fam]))
    for r in by_family[fam][:3]:
        print("-" * 80)
        print(r["id"], "tier", r["design_tier"], "lb", r["lower_bound"], "limit", r["value_limit"])
        print("start", r["starting_values"], "bits", [v.bit_length() for v in r["starting_values"]])
        ts = r["targets"]
        print("ntargets", len(ts))
        for t in ts[:20]:
            print("  t=", t, "bits", t.bit_length())

# small-difference structure among targets
print("\n" + "=" * 90)
print("Pairwise small differences (|a-b| < 2^16) counts per puzzle, and min |a-b|:")
for fam in ["tiny", "multiplicative", "shared", "independent", "mixed"]:
    counts = []
    for r in by_family[fam]:
        ts = r["targets"]
        diffs = sorted(abs(a - b) for a, b in combinations(ts, 2))
        counts.append((sum(1 for d in diffs if d < 1 << 16), diffs[0] if diffs else 0, len(ts)))
    print(fam, "avg small-diff pairs:", sum(c[0] for c in counts) / len(counts), "median min diff bits:", sorted(c[1] for c in counts)[len(counts)//2].bit_length())

# ratio structure: for targets t, look at t // g and small remainders
print("\n" + "=" * 90)
print("Check target = q*B + r with small q (1..16) for candidate B from gcd/pairs:")
for fam in ["shared", "multiplicative"]:
    for r in by_family[fam][:2]:
        ts = sorted(r["targets"])
        t1 = ts[0]
        best = []
        # try each small q, approximate B = t1//q, check how many targets are near multiples of B
        for q in range(1, 17):
            B = t1 // q
            if B <= 1:
                continue
            small = sum(1 for t in ts if (t % B) < (1 << 14) or (B - t % B) < (1 << 14))
            smallq = sum(1 for t in ts if t // B <= 32)
            best.append((small, B, q, smallq))
        best.sort(reverse=True)
        print(r["id"], "top B candidates (count small-remainder, B, q, count t//B<=32):")
        for b in best[:5]:
            print("   ", b, "Bbits", b[1].bit_length())
