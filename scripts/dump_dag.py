import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, sys, collections
DATA = os.path.join(ROOT, 'data')
SUB = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'submission_merge.csv')
pid = sys.argv[1] if len(sys.argv) > 1 else "scored_0004"

p = None
with open(f"{DATA}\\puzzles.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r["id"] == pid:
            p = {"starting_values": json.loads(r["starting_values"]), "targets": json.loads(r["targets"]),
                 "value_limit": int(r["value_limit"])}
            break
prog = None
with open(SUB, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r["id"] == pid:
            prog = json.loads(r["program"])
            break

regs = [None] * 48
for i, v in enumerate(p["starting_values"]):
    regs[i] = v
targets = set(p["targets"])
# map value -> list of steps producing it; use last producer for simplicity
prod = {}  # value -> (step, op, a, b)
reads = collections.Counter()
steps = []
for step, (op, i, j, d) in enumerate(prog):
    a, b = regs[i], regs[j]
    reads[a] += 1
    reads[b] += 1
    if op == "+": r = a + b
    elif op == "-": r = a - b
    elif op == "*": r = a * b
    else: r = a // b
    regs[d] = r
    prod[r] = (step, op, a, b)
    steps.append((step, op, a, b, r))

# consumers per value
cons = collections.defaultdict(int)
for step, op, a, b, r in steps:
    cons[a] += 1
    cons[b] += 1

def name(v):
    if v in p["starting_values"]:
        return f"S{ p['starting_values'].index(v)}={v}"
    if v in targets:
        return f"T[{v}]"
    return str(v)

print(f"{pid} len={len(prog)} starts={p['starting_values']} ntargets={len(targets)}")
for step, op, a, b, r in steps:
    tag = "T" if r in targets else ("H" if r not in p["starting_values"] else "S")
    used = cons[r]
    print(f"{step:4d} {tag} {r:>22d} = {a:>22d} {op} {b:>22d}   used={used}  bits={r.bit_length()}")
