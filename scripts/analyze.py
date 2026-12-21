import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, statistics, collections, time
import pandas as pd

DATA = os.path.join(ROOT, 'data')
import sys
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from elfcore import simulate, load_puzzle_csv, load_submission_csv

t0 = time.time()
prac = load_puzzle_csv(f"{DATA}\\practice_puzzles.csv")
scored = load_puzzle_csv(f"{DATA}\\puzzles.csv")
sub = load_submission_csv(f"{DATA}\\sample_submission.csv")
print("load", time.time() - t0)

print("\n=== practice ===")
print("families", collections.Counter(r["family"] for r in prac))
print("tiers", collections.Counter(r["design_tier"] for r in prac))
print("family x tier", collections.Counter((r["family"], r["design_tier"]) for r in prac))
for name, rows in [("practice", prac), ("scored", scored)]:
    nstart = [len(r["starting_values"]) for r in rows]
    ntarg = [len(r["targets"]) for r in rows]
    vlim = [r["value_limit"] for r in rows]
    lb = [r["lower_bound"] for r in rows] if "lower_bound" in rows[0] else [len(set(r["targets"]) - set(r["starting_values"])) for r in rows]
    in_start = [len(set(r["targets"]) & set(r["starting_values"])) for r in rows]
    print(f"\n--- {name}: {len(rows)} puzzles ---")
    print("n_start min/med/max", min(nstart), statistics.median(nstart), max(nstart))
    print("n_targets min/med/max", min(ntarg), statistics.median(ntarg), max(ntarg))
    print("value_limit min/med/max", min(vlim), statistics.median(vlim), max(vlim))
    print("lower_bound min/med/max/sum", min(lb), statistics.median(lb), max(lb), sum(lb))
    print("targets already in start: min/med/max", min(in_start), statistics.median(in_start), max(in_start))
    print("targets per puzzle distribution:", collections.Counter(ntarg).most_common(10))
    print("sample starting_values:", [r["starting_values"] for r in rows[:5]])

# sample submission stats
steps = []
errs = []
bad = 0
for r in scored:
    prog = sub[r["id"]]
    ok, msg, regs, produced, n = simulate(r["starting_values"], r["value_limit"], prog, r["registers"], r["targets"])
    steps.append(n)
    if not ok:
        bad += 1
        errs.append((r["id"], msg))
print("\n=== sample submission ===")
print("total steps", sum(steps), "mean", statistics.mean(steps), "min", min(steps), "max", max(steps))
print("invalid:", bad, errs[:5])
print("sample steps per puzzle percentiles:", [sorted(steps)[int(len(steps)*p)] for p in (0, .25, .5, .75, .99)])

# lower bound sum vs sample
lb_sum = sum(len(set(r["targets"]) - set(r["starting_values"])) for r in scored)
print("lower bound sum:", lb_sum)
print("sample / lb ratio:", sum(steps) / lb_sum)
