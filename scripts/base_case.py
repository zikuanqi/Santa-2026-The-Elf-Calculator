import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, sys
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from base_lib import detect

DATA = os.path.join(ROOT, 'data')
SUB = os.path.join(ROOT, 'submission_merge.csv')
pid = sys.argv[1] if len(sys.argv) > 1 else "scored_0008"

p = None
with open(f"{DATA}\\puzzles.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r["id"] == pid:
            p = (json.loads(r["starting_values"]), json.loads(r["targets"]), int(r["value_limit"]))
prog = None
with open(SUB, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r["id"] == pid:
            prog = json.loads(r["program"])

print(pid, "starts", p[0], "limit", p[2], "len", len(prog), "ntargets", len(p[1]))
print("targets:")
for t in p[1]:
    print("  ", t, t.bit_length(), "b")
ch = detect(p[0], p[1], p[2])
for B, sp in ch:
    print("\nBASE", B, "bits", B.bit_length(), "support", len(sp))
    for t, (k, r) in sorted(sp.items()):
        print(f"   t={t} = {k}*B + ({r})")
    # relationship of B to starts / targets
    S = p[0]
    print("  B mod starts:", [B % s for s in S], " B/gcd:", [B // __import__('math').gcd(B, s) for s in S])
    print("  B near targets?", min((abs(B - t), t) for t in p[1] + S))

# dump program values
regs = list(p[0]) + [None] * (48 - len(p[0]))
vals = []
for step, (op, i, j, d) in enumerate(prog):
    a, b = regs[i], regs[j]
    v = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
    regs[d] = v
    vals.append(v)
V = set(vals) | set(p[0])
print("\nprogram distinct values:", len(V))
for B, sp in ch:
    print("base", B, "present 1..16:", [k for k in range(1, 17) if k * B in V],
          "present as divisor:", [v // B for v in V if v % B == 0][:10])
