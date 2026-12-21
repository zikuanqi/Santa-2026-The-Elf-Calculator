import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Full submission validation: exact rules + format/limits. Usage: python validate_submission.py <submission.csv>"""
import sys, os, csv, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elfcore import simulate

ROOT = ROOT
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "submission.csv")

puzzles = {}
with open(os.path.join(ROOT, "data", "puzzles.csv"), encoding="utf-8") as f:
    for r in csv.DictReader(f):
        puzzles[r["id"]] = (json.loads(r["starting_values"]), json.loads(r["targets"]),
                            int(r["value_limit"]), int(r["registers"]))

rows = []
with open(path, encoding="utf-8", newline="") as f:
    rd = csv.reader(f)
    header = next(rd)
    assert header == ["id", "program"], f"bad header {header}"
    for r in rd:
        rows.append(r)
assert len(rows) == 1000, f"rows {len(rows)}"
ids = [r[0] for r in rows]
assert set(ids) == set(puzzles) and len(set(ids)) == 1000, "id set mismatch"
total = 0
bad = 0
max_len = 0
max_bytes = 0
for pid, pstr in rows:
    starts, targets, L, NR = puzzles[pid]
    prog = json.loads(pstr)
    assert isinstance(prog, list)
    if len(prog) > 4096:
        print(pid, "too many instructions", len(prog)); bad += 1
    if len(pstr.encode("utf-8")) > 131072:
        print(pid, "cell too large"); bad += 1
    ok, msg, regs, produced, n = simulate(starts, L, prog, NR, targets)
    if not ok:
        print(pid, "INVALID:", msg); bad += 1
    total += n
    max_len = max(max_len, n)
    max_bytes = max(max_bytes, len(pstr.encode("utf-8")))
print(f"file: {path}")
print(f"rows: {len(rows)}  invalid: {bad}  total_instructions: {total}")
print(f"max_instructions_per_puzzle: {max_len}  max_cell_bytes: {max_bytes}")
print("VALID" if bad == 0 else "INVALID")
sys.exit(0 if bad == 0 else 1)
