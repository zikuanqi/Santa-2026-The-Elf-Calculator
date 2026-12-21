import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, sys, collections, math
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

DATA = os.path.join(ROOT, 'data')
SUB = os.path.join(ROOT, 'submission_merge.csv')

puzzles = {}
with open(f"{DATA}\\puzzles.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        puzzles[r["id"]] = {
            "starting_values": json.loads(r["starting_values"]),
            "targets": json.loads(r["targets"]),
            "value_limit": int(r["value_limit"]),
        }
progs = {}
with open(SUB, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        progs[r["id"]] = json.loads(r["program"])

import pandas as pd
ps = pd.read_csv(os.path.join(ROOT, 'public', 'santa-2026-two-program-lineages', 'puzzle_stats.csv'))
fam = dict(zip(ps.id, ps.family))


def analyze(pid):
    p = puzzles[pid]
    prog = progs[pid]
    regs = [None] * 48
    for i, v in enumerate(p["starting_values"]):
        regs[i] = v
    val_of_reg_version = {}
    written = []  # (value, step, op, a, b)
    targets = set(p["targets"])
    tclose = {}
    produced = set(p["starting_values"])
    for step, (op, i, j, d) in enumerate(prog):
        a, b = regs[i], regs[j]
        if op == "+":
            r = a + b
        elif op == "-":
            r = a - b
        elif op == "*":
            r = a * b
        else:
            r = a // b
        if r in targets and r not in tclose:
            tclose[r] = (op, a, b, step)
        regs[d] = r
        written.append((step, r, op, a, b))
        produced.add(r)
    print("=== ", pid, "family", fam.get(pid), "len", len(prog), "ntargets", len(targets))
    print("distinct produced:", len(produced), "targets", len(targets), "helpers", len(produced - targets - set(p["starting_values"])))
    ops = collections.Counter(x[2] for x in written)
    print("op counts:", dict(ops))
    # target closing stats
    gaps = []
    small_operands = collections.Counter()
    for t in sorted(targets):
        if t in tclose:
            op, a, b, step = tclose[t]
            big, small = max(a, b), min(a, b)
            gap = big.bit_length() - small.bit_length()
            gaps.append(gap)
            if op in "+-" and gap >= 8:
                small_operands[small] += 1
            print(f"  t={t} ({t.bit_length()}b) = {a} {op} {b}  step {step}  gap {gap}")
    print("median gap", sorted(gaps)[len(gaps)//2], "small operand reuse (count>1):", [(s, c) for s, c in small_operands.most_common(8)])
    # how many targets share the same small operand?
    print("distinct small operands:", len(small_operands), "total target-cones:", sum(small_operands.values()))


if __name__ == "__main__":
    ids = sys.argv[1:] or ["scored_0001", "scored_0004", "scored_0006", "scored_0008", "scored_0003"]
    for pid in ids:
        analyze(pid)
        print()
