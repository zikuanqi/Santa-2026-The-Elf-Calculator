import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, sys

DATA = os.path.join(ROOT, 'data')
SUB = os.path.join(ROOT, 'submission_merge.csv')
ids = sys.argv[1:] or ["scored_0365", "scored_0490", "scored_0600", "scored_0676", "scored_0721", "scored_0883", "scored_0887"]
P = {}
with open(f"{DATA}\\puzzles.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        P[r["id"]] = (json.loads(r["starting_values"]), json.loads(r["targets"]), int(r["value_limit"]))
S = {}
with open(SUB, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        S[r["id"]] = json.loads(r["program"])

for pid in ids:
    s, t, L = P[pid]
    prog = S[pid]
    print("=" * 70)
    print(pid, "starts", s, "targets", t, "limit", L, "len", len(prog))
    regs = list(s) + [None] * (48 - len(s))
    for i, (op, a, b, d) in enumerate(prog):
        x, y = regs[a], regs[b]
        v = x + y if op == "+" else x - y if op == "-" else x * y if op == "*" else x // y
        regs[d] = v
        print(f"  {i}: {x} {op} {y} -> {v}  (reg {d})", "  <-- TARGET" if v in t else "")
