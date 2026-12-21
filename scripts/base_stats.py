import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, sys, time, collections
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from base_lib import detect

DATA = os.path.join(ROOT, 'data')
SUB = os.path.join(ROOT, 'submission_merge.csv')

puzzles = {}
with open(f"{DATA}\\puzzles.csv", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        puzzles[r["id"]] = (json.loads(r["starting_values"]), json.loads(r["targets"]), int(r["value_limit"]))

progs = {}
with open(SUB, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        progs[r["id"]] = json.loads(r["program"])


def vals(p, prog):
    sv = p[0]
    reg = list(sv) + [None] * (48 - len(sv))
    out = set(sv)
    for op, i, j, d in prog:
        a, b = reg[i], reg[j]
        v = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
        reg[d] = v
        out.add(v)
    return out


t0 = time.time()
rows = []
nbase = 0
absent = 0
for pid, p in puzzles.items():
    ch = detect(p[0], p[1], p[2])
    V = vals(p, progs[pid])
    miss = []
    for B, sp in ch:
        present = any(k * B in V for k in range(1, 17))
        if not present:
            miss.append(B)
    nbase += len(ch)
    if miss:
        absent += 1
    rows.append((pid, len(ch), len(miss), len(progs[pid]), [b for b in miss]))
print("elapsed", round(time.time() - t0, 1))
print("puzzles with bases:", sum(1 for r in rows if r[1] > 0), "bases total:", nbase, "puzzles with absent base:", absent)
import json as J
J.dump(rows, open(os.path.join(ROOT, 'base_detect_scored.json'), "w"))
# print some examples
for r in rows:
    if r[2] > 0 and r[1] >= 2:
        print(r[0], "bases", r[1], "absent", r[2], "len", r[3], "Bbits", [b.bit_length() for b in r[4][:4]])
        if r[0] > "scored_0060":
            break
