import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sys, json, csv, time
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from cpsat_search2 import solve, load_all, replay_info
from build_program import build, verify_build

P, S = load_all()
pid = "scored_0008"
starts, targets, L = P[pid]
prog = list(S[pid])
# find a legal extra instruction producing a value not already in the value set
written, _ = replay_info(starts, prog)
V = set(written) | set(starts)
regs = list(starts) + [None] * (48 - len(starts))
for op, i, j, d in prog:
    a, b = regs[i], regs[j]
    v = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
    regs[d] = v
# choose two live registers at end producing a new value <= L
extra = None
for d in range(48):
    if regs[d] is None:
        continue
for i in range(48):
    if regs[i] is None:
        continue
    for j in range(i, 48):
        if regs[j] is None:
            continue
        for op, r in (("+", regs[i] + regs[j]), ("*", regs[i] * regs[j])):
            if 0 < r <= L and r not in V:
                extra = [op, i, j, 47]
                break
        if extra:
            break
    if extra:
        break
if not extra:
    print("no extra found"); sys.exit(0)
prog2 = prog + [extra]
print("extra instruction:", extra, "new len", len(prog2))
for hard in (True, False):
    t0 = time.time()
    res = solve(pid, starts, targets, L, prog2, 15, workers=2, seed=1, hard_bound=hard)
    print("hard_bound", hard, "->", None if res is None else {k: res.get(k) for k in ("status", "obj", "m", "C", "R", "elapsed")})
    if res and "chosen" in res:
        Vp = set(res["chosen"])
        b = build(starts, Vp | set(starts), targets, L, attempts=50, seed=1)
        print("build:", None if b is None else (len(b[0]), b[1]))
