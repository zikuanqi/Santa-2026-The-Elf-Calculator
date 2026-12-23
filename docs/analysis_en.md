# Santa 2026 — Analysis Notes (English)

*Mirror of `docs/analysis.md` (Chinese detailed notes), condensed. Numbers below are from our
runs up to 2026-12-22; the leaderboard moves continuously.*

## 1. Data and baseline

- **Scored set:** 1,000 puzzles; 28–32 targets per puzzle (26,898 targets not present in
  `starting_values`, the trivial lower bound on total instructions); 1–8 starting values;
  `value_limit` ≤ 1e18; 48 registers.
- **Practice set:** 200 puzzles with `family` (`shared`, `mixed`, `independent`,
  `multiplicative`, `tiny`), `design_tier`, `lower_bound`.
- **Sample submission:** valid on all 1,000 puzzles, total **1,490,379** instructions
  (mean 1,490 instructions per puzzle).
- **Score:** total instruction count over the 1,000 programs; lower is better.
- **Leaderboard reference (2026-12-23 00:12 UTC snapshot, 7,117 teams):** 1st 119,119; top 5% 123,883;
  top 2% 123,591. Our best submission: **123,895** (ref 60301791), ≈ rank 429.

## 2. Structure of targets and programs

- Targets are almost always "big anchor ±/× small offset/multiplier". In frontier programs the
  final operation for a target is `+`/`-` ~82%, `*` ~17.5%, `/` ~0.5%; the bit gap between the
  large and small operand is usually 15–30 bits.
- Typical program: first build a pool of small constants (e.g. 2, 3, 6, 8, 9, 11, 14, 19, 30, 60,
  124, 248, 498, 1993, 2880, 3986, 55866, 63792, 89109 ...), then "anchors" as products of them
  (e.g. 160894080 = 55866 × 2880, 4069419264 = 63792²), then targets as anchor × small multiplier
  ± small offset.
- `independent` puzzles have no small target-to-target differences (median min |t_i − t_j| ≈ 2^40),
  long programs (average 182.8 instructions for 28 targets), and 158/242 hit the 48-register wall.
  `multiplicative` puzzles have many small differences / common multiples and short programs
  (average 74.6 instructions for 26 targets).

## 3. Hidden bases

- Detect `t = q·B + r` with continued-fraction convergents and GCDs (`scripts/base_lib.py`,
  reimplementation of the public detector): bases found in 656/1,000 puzzles; 517/1,000 have at
  least one "missing base" (B or kB, k≤16, absent from the current program's value set).
- Injecting a single missing base into the value set and running a bitset deletion audit
  (`scripts/base_set_search.py`) found 0 net value-set reductions. Group injection
  (B + small multipliers/residues + multiples) also found 0.

## 4. Tightness of the public frontier

- In 1,000 frontier programs only scored_0450 computes a value twice; there are no dead
  instructions. So `total instructions = #distinct computed values` holds on 999/1,000 puzzles.
- Consequence: changing only derivation order/recipes cannot reduce instructions; an improvement
  must introduce new values (or fewer values) and a valid schedule within 48 registers.
- Public CP-SAT study: 688/1,000 puzzles proved optimal over a ~370-value inversion-priced
  universe; the other 312 feasible at the same size; no shorter program found in that universe.
- Public engines (triwalk etc.) are essentially saturated on the frontier after hundreds of
  CPU-hours; however, new engines and specialized notebooks keep improving it: the slow-cooling
  engine (`fleongg/santa-2026-slow-cooling-engine-and-programs`) contributed 57 of 84 moves
  (-121 instructions) in two days around Dec 17–19.

## 5. Refreshing public sources

- Our pipeline downloads public datasets and notebook outputs, validates every program against
  the exact referee, keeps the shortest valid program per puzzle, and submits only strict
  improvements. This is the most reliable source of gains: our score went 124,457 (Dec 15) →
  124,161 (Dec 21).
- Public communities keep producing 1–3 instruction improvements via specialized moves
  ("rebuilding targets", "shortcut from scratch", value-set annealing / LNS, slow-cooling).

## 6. Engineering notes

- **Submission upload:** `www.googleapis.com` timed out on this machine; the resumable upload URL
  works when its host is changed to `storage.googleapis.com` (`scripts/submit_alt.py`). Retry on
  transient failures.
- **Engine build:** Windows MinGW GCC 9.2 lacks `__int128`/`clock_gettime`; use WSL Ubuntu 24.04
  with g++ 13 (`scripts/build_linux.sh`). No GPU on the dev machine (14 cores / 20 threads).
- **Loop:** refresh (discover/pull kernels/merge) → `run_all`-style validate → submit if strictly
  better. `refresh_only.py` runs it every 15 minutes; `slowcool_scheduler.py` runs continuous
  slow-cooling batches.

## 7. Negative results (do not repeat)

- hyperwalk, LNS, triwalk sweeps at 12–60 s per puzzle over all/priority puzzles: 0 improvements.
- "Add 1 new value, remove ≥2 old values" exhaustive audit (`oneadd_search.py`): 0 net reductions;
  only 2 equal-length plateau moves (scored_0355 with w=13792, scored_0879 with w=8).
- Hidden-base group injection, cross-program value-set recombination, kirilltym `shortcut.py`
  scan, CP-SAT (K=250) infeasibility proofs / K=800 unknown: 0 improvements.
- Slow-cooling 30-minute runs from frontier or constructor starts: 0; 96-minute runs from
  constructor starts reached the frontier on 2 puzzles (ties) but did not beat it. Long runs need
  good starts; near-frontier alternative starts from `bank.csv` were added for that reason.
