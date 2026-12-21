"""Core simulator / validator for Santa 2026 'The Elf Calculator'.

Instruction format: [op, i, j, d]
  - op in + - * /
  - reads registers i, j (both must be defined)
  - writes result to d
  - all values must be positive integers <= value_limit
  - subtraction only if a > b
  - division only if a % b == 0 (exact)
  - both operands read before write
"""
import json
import csv

OPS = {"+", "-", "*", "/"}


def simulate(starting_values, value_limit, program, registers=48, targets=None):
    """Replay a program.

    Returns (valid, error_message, final_state, produced_values, n_steps).
    produced_values is the set of values that ever appeared (including initial).
    Raises nothing; validity check is explicit.
    """
    regs = [None] * registers
    produced = set()
    for idx, v in enumerate(starting_values):
        if idx >= registers:
            return False, "too many starting values", None, produced, 0
        if not (isinstance(v, int) and v > 0):
            return False, f"invalid starting value {v}", None, produced, 0
        regs[idx] = v
        produced.add(v)

    n = 0
    for step, ins in enumerate(program):
        if not (isinstance(ins, list) and len(ins) == 4):
            return False, f"step {step}: malformed instruction {ins!r}", None, produced, n
        op, i, j, d = ins
        if op not in OPS:
            return False, f"step {step}: bad op {op!r}", None, produced, n
        if not (isinstance(i, int) and isinstance(j, int) and isinstance(d, int)):
            return False, f"step {step}: non-int register index", None, produced, n
        if not (0 <= i < registers and 0 <= j < registers and 0 <= d < registers):
            return False, f"step {step}: register index out of range", None, produced, n
        a, b = regs[i], regs[j]
        if a is None or b is None:
            return False, f"step {step}: undefined source register ({i}={a}, {j}={b})", None, produced, n
        if op == "+":
            r = a + b
        elif op == "-":
            if a <= b:
                return False, f"step {step}: subtraction not positive ({a}-{b})", None, produced, n
            r = a - b
        elif op == "*":
            r = a * b
        else:
            if a % b != 0:
                return False, f"step {step}: non-exact division {a}/{b}", None, produced, n
            r = a // b
        if r <= 0 or r > value_limit:
            return False, f"step {step}: value {r} out of range [1,{value_limit}]", None, produced, n
        regs[d] = r
        produced.add(r)
        n += 1

    if targets is not None:
        missing = [t for t in targets if t not in produced]
        if missing:
            return False, f"missing targets: {missing[:5]}...", None, produced, n
    return True, "", regs, produced, n


def score_programs(puzzles, programs_by_id):
    """Return (total_steps, per_puzzle dict, errors list)."""
    total = 0
    per = {}
    errors = []
    for row in puzzles:
        pid = row["id"]
        prog = programs_by_id.get(pid)
        if prog is None:
            errors.append(f"{pid}: missing program")
            continue
        ok, msg, regs, produced, n = simulate(
            row["starting_values"], row["value_limit"], prog,
            registers=row.get("registers", 48), targets=row["targets"])
        per[pid] = n
        total += n
        if not ok:
            errors.append(f"{pid}: {msg}")
    return total, per, errors


def load_puzzle_csv(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            d = dict(r)
            for c in ("starting_values", "targets"):
                if c in d:
                    d[c] = json.loads(d[c])
            for c in ("value_limit", "registers", "lower_bound"):
                if c in d and d[c] != "":
                    d[c] = int(d[c])
            rows.append(d)
    return rows


def load_submission_csv(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[r["id"]] = json.loads(r["program"])
    return out


def write_submission_csv(path, programs, ids):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "program"])
        for pid in ids:
            w.writerow([pid, json.dumps(programs[pid], separators=(",", ":"))])
