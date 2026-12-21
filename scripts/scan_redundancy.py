import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, collections, sys
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from elfcore import simulate

ROOT = ROOT
P = {}
with open(rf"{ROOT}\data\puzzles.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        P[r["id"]] = (json.loads(r["starting_values"]), json.loads(r["targets"]), int(r["value_limit"]))
S = {}
with open(rf"{ROOT}\submission_merge.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        S[r["id"]] = json.loads(r["program"])

dup_progs = []
dead_progs = []
for pid, prog in S.items():
    starts, targets, L = P[pid]
    regs = list(starts) + [None] * (48 - len(starts))
    seen = {}
    writes = []
    for step, (op, i, j, d) in enumerate(prog):
        a, b = regs[i], regs[j]
        v = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
        regs[d] = v
        writes.append(v)
        seen.setdefault(v, []).append(step)
    dups = {v: s for v, s in seen.items() if len(s) > 1}
    if dups:
        dup_progs.append((pid, len(prog), sum(len(s)-1 for s in dups.values()), len(dups)))
    # dead: values written that are neither target nor read as operand later
    # compute last reads by replaying with value identity not needed; just check values used in operands
    # re-simulate collecting operand values
    regs = list(starts) + [None] * (48 - len(starts))
    operand_vals = set()
    targets_seen = set(starts) & set(targets)
    for step, (op, i, j, d) in enumerate(prog):
        a, b = regs[i], regs[j]
        operand_vals.add(a); operand_vals.add(b)
        v = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
        regs[d] = v
        if v in targets:
            targets_seen.add(v)
    used = operand_vals | targets_seen | set(starts)
    dead = [v for v in set(writes) if v not in used]
    if dead:
        dead_progs.append((pid, len(prog), len(dead)))

print("programs:", len(S))
print("programs with duplicate computed values:", len(dup_progs), "total extra writes:", sum(d[2] for d in dup_progs))
for d in sorted(dup_progs, key=lambda x: -x[2])[:20]:
    print("  ", d)
print("programs with dead values:", len(dead_progs), "total dead:", sum(d[2] for d in dead_progs))
for d in sorted(dead_progs, key=lambda x: -x[2])[:10]:
    print("  ", d)
