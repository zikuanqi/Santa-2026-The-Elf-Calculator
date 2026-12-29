"""Build the Kaggle notebook (latest solution) and kernel-metadata.json."""
import json, os

ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_DIR = os.path.join(ROOT, "kaggle_publish", "kernel")
os.makedirs(OUT_DIR, exist_ok=True)

NB_NAME = "santa-2026-latest-solution-123769-walkthrough"
SLUG = "zikuanqi/santa-2026-latest-solution-123769-walkthrough"
DATASET = "zikuanqi/santa-2026-latest-solution-123769"


def md(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src}


def code(src):
    return {"cell_type": "code", "metadata": {}, "execution_count": None,
            "outputs": [], "source": src}


cells = []

cells.append(md("""# Santa 2026 — The Elf Calculator: Latest Solution (123,591 instructions)

**Public leaderboard score of this solution: 123,591** (Kaggle ref `60657953`, submitted 2026-12-29 17:10 UTC).

*Version 4 (2026-12-29): updated to 123,591; the kernel URL keeps its original slug.*

This notebook is the runnable companion of our current best solution for the Kaggle competition
[Santa 2026 - The Elf Calculator](https://www.kaggle.com/competitions/santa-2026/overview).

- **Full pipeline, C++ engines, analysis notes:** https://github.com/zikuanqi/Santa-2026-The-Elf-Calculator
- **Attached data:** dataset `zikuanqi/santa-2026-latest-solution-123769` (latest `submission.csv` + metadata)
- **Competition data:** attached via the competition source (`puzzles.csv`, `sample_submission.csv`)

**What this notebook does**

1. Loads the latest submission (1,000 programs) from the attached dataset and the official `puzzles.csv`.
2. Replays every program with a **self-contained exact referee** implementing the official rules
   (48 registers, positive integers ≤ `value_limit`, exact division, positive subtraction, every target produced).
3. Recomputes the total instruction count (should be **123,591**), reports statistics and errors.
4. Writes a verified `submission.csv` to `/kaggle/working/submission.csv` — ready to submit.
5. Summarizes how the solution was produced (public frontier refresh + slow-cooling search)
   and how to reproduce / keep improving it. No internet access is needed to run this notebook.

**中文摘要**：本 notebook 加载随附数据集中当前最新的提交（1,000 题，总分 **123,591**），用自包含的精确 referee
逐题重放校验、重新计分并写出 `submission.csv`；同时说明解法来源（公开前沿自动刷新 + slow-cooling 长冷却搜索）、
自研改进与负结果，以及复现/继续优化的入口（GitHub 仓库）。

**Result at a glance**

| Item | Value |
|---|---:|
| Score (sum of instructions) | **123,591** |
| Scored puzzles | 1,000 |
| Official sample_submission baseline | 1,490,379 |
| Leaderboard snapshot 2026-12-29 09:12 UTC | 8,042 teams; 1st 118,117; top 5% 123,506; top 2% 122,930 |
| Our approximate rank | ~904 / 8,042 (top ~11.2%) |
| Verification | 1,000 / 1,000 programs valid |
"""))

cells.append(md("""## 1. Setup — locate the attached inputs

The competition data is mounted from the `santa-2026` competition source; the latest solution comes from
the attached dataset `zikuanqi/santa-2026-latest-solution-123769`.
"""))

cells.append(code("""from pathlib import Path
import csv, json, math

IN = Path("/kaggle/input")
OUT = Path("/kaggle/working")
OUT.mkdir(parents=True, exist_ok=True)


def first_existing(paths):
    for p in paths:
        if p is not None and p.exists():
            return p
    return None


# Official competition data (competition_sources: santa-2026)
puzzle_path = first_existing([
    IN / "santa-2026" / "puzzles.csv",
    *sorted(IN.glob("**/puzzles.csv")),
])
sample_path = first_existing([
    IN / "santa-2026" / "sample_submission.csv",
    *sorted(IN.glob("**/sample_submission.csv")),
])

# Latest solution dataset (dataset_sources)
sol_path = None
for p in sorted(IN.glob("**/submission.csv")):
    if "latest-solution" in str(p):
        sol_path = p
        break
if sol_path is None:
    sol_path = first_existing(sorted(IN.glob("**/submission.csv")))

print("puzzles :", puzzle_path)
print("solution:", sol_path)
print("sample  :", sample_path)
"""))

cells.append(md("""## 2. Self-contained exact referee

This is an independent implementation of the competition's program semantics
(the same logic as `scripts/elfcore.py` in the GitHub repository):

- A program is a JSON list of instructions `[op, i, j, d]`; `op` ∈ `+ - * /`.
- Registers start with `starting_values` (rest are empty); 48 registers in total.
- Each instruction reads registers `i`, `j` (both must be defined), computes `r`,
  and writes it to register `d`.
- All produced values must be positive integers ≤ `value_limit`.
- `-` requires `a > b` (positive result); `/` requires `a % b == 0` (exact division).
- A target counts as produced if it appears at any time (initial values included).
- Total score = sum of instruction counts over the 1,000 scored puzzles (lower is better).
"""))

cells.append(code("""OPS = {"+", "-", "*", "/"}


def simulate(starting_values, value_limit, program, registers=48, targets=None):
    \"\"\"Replay a program with the official rules.

    Returns (valid, error_message, final_state, produced_values, n_steps).
    \"\"\"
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


def load_puzzles(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            d = dict(r)
            d["starting_values"] = json.loads(d["starting_values"])
            d["targets"] = json.loads(d["targets"])
            for c in ("value_limit", "registers"):
                if c in d and d[c] != "":
                    d[c] = int(d[c])
            rows.append(d)
    return rows


def load_submission(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[r["id"]] = json.loads(r["program"])
    return out


def score_submission(puzzles, sub):
    total = 0
    lengths = {}
    errors = []
    for p in puzzles:
        pid = p["id"]
        prog = sub.get(pid)
        if prog is None:
            errors.append((pid, "missing program"))
            continue
        ok, msg, regs, produced, n = simulate(
            p["starting_values"], p["value_limit"], prog,
            p.get("registers", 48), p["targets"])
        lengths[pid] = n
        total += n
        if not ok:
            errors.append((pid, msg))
    return total, lengths, errors
"""))

cells.append(md("""## 3. Verify the latest solution (123,591)

The dataset `zikuanqi/santa-2026-latest-solution-123769` is a fixed snapshot of the submission
submitted at 2026-12-29 17:10 UTC (ref `60657953`). The cell below reproduces its validation and score.
"""))

cells.append(code("""PUBLISHED_TOTAL = 123591

puzzles = load_puzzles(puzzle_path)
sub = load_submission(sol_path)

print(f"puzzles loaded        : {len(puzzles)}")
print(f"programs in submission: {len(sub)}")

missing_ids = [p["id"] for p in puzzles if p["id"] not in sub]
extra_ids = sorted(set(sub) - {p["id"] for p in puzzles})
total, lengths, errors = score_submission(puzzles, sub)

# Basic format limits: <= 4096 instructions per program, <= 128 KiB per cell
max_len = max(lengths.values())
max_cell = max(len(json.dumps(sub[p["id"]], separators=(",", ":"))) for p in puzzles)

print(f"missing ids           : {len(missing_ids)}")
print(f"extra ids             : {len(extra_ids)}")
print(f"invalid programs      : {len(errors)}")
print(f"total instructions    : {total}")
print(f"mean per puzzle       : {total / len(puzzles):.2f}")
print(f"max instructions      : {max_len} (limit 4096)")
print(f"max cell size (chars) : {max_cell} (limit 131072 bytes)")
print(f"matches published 123,591: {total == PUBLISHED_TOTAL}")

if errors:
    print("first errors:", errors[:10])
assert len(puzzles) == 1000
assert len(sub) == 1000
assert not errors, "the submission must be valid"
assert max_len <= 4096
"""))

cells.append(md("""## 4. Statistics and baseline comparison

A few numbers that show what the solution looks like: instruction-count distribution, the longest
programs, and the improvement over the official `sample_submission.csv` baseline.
"""))

cells.append(code("""from collections import Counter

cnt = Counter(lengths.values())
keys = sorted(cnt)
print("shortest 5 puzzles :", [(k, cnt[k]) for k in keys[:5]])
print("longest 5 lengths  :", [(k, cnt[k]) for k in keys[-5:]])

print("\\nTop 10 longest programs:")
for pid, n in sorted(lengths.items(), key=lambda kv: -kv[1])[:10]:
    print(f"  {pid}: {n} instructions")

if sample_path is not None:
    base = load_submission(sample_path)
    base_total = sum(len(p) for p in base.values())
    print(f"\\nsample_submission total: {base_total:,}")
    print(f"our total              : {total:,}")
    print(f"improvement            : {base_total - total:,} instructions "
          f"({100.0 * (base_total - total) / base_total:.2f}%)")
"""))

cells.append(md("""## 5. Write the verified submission

Writes the validated snapshot to `/kaggle/working/submission.csv` (1,000 rows `id,program`,
compact JSON, UTF-8). This is the file you can submit to the competition.
"""))

cells.append(code("""out_path = OUT / "submission.csv"
with open(out_path, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "program"])
    for p in puzzles:
        w.writerow([p["id"], json.dumps(sub[p["id"]], separators=(",", ":"))])

print("wrote", out_path, f"({out_path.stat().st_size:,} bytes)")
print("first 250 characters:")
print(out_path.read_text(encoding="utf-8")[:250])
"""))

cells.append(md("""## 6. How this solution was built

The solution is a **per-puzzle minimum merge** of validated programs: public frontier programs
(Apache-2.0 / CC0-1.0 where stated by their authors) plus improvements found by our slow-cooling search.
Full code and documentation: https://github.com/zikuanqi/Santa-2026-The-Elf-Calculator

### 6.1 Exact referee and merge pipeline

- `scripts/elfcore.py` — exact referee (replay, rule check, score).
- `scripts/merge_public.py` — scans every candidate CSV (`id,program`), replays every program,
  and keeps the shortest valid program per puzzle; writes `submission_merge.csv`.
- `scripts/validate_submission.py` — full independent validation before any submission.
- `scripts/finalize.py` — merge → validate → submit only when strictly better.

### 6.2 Public frontier refresh (the main source of gains)

The public frontier moves every day. A persistent loop
(`scripts/refresh_only.py`, every 15 minutes) does:

1. `scripts/discover_datasets.py` — lists `santa-2026` datasets sorted by update time and downloads
   new/changed ones (≤ 30 MB) into `public/`.
2. `scripts/pull_kernels.py` — pulls recent notebook CSV outputs into `public/kernels/`.
3. `scripts/merge_public.py` — validates everything and takes the per-puzzle minimum.
4. If the total is strictly lower than the best submitted score, submit and update `submissions.json`.

Score history of our submitted best (all from auto-refresh + self-found gains):

| Date | Best score |
|---|---:|
| 2026-12-16 | 124,457 |
| 2026-12-17 | 124,430 |
| 2026-12-19 | 124,307 → 124,221 |
| 2026-12-20 | 124,184 |
| 2026-12-21 | 124,161 |
| 2026-12-22 | 124,146 → 124,128 |
| 2026-12-23 | 123,895 → 123,871 |
| 2026-12-24 | 123,831 |
| 2026-12-25 | 123,788 |
| 2026-12-26 | **123,769** |
| 2026-12-27 | **123,699** |
| 2026-12-28 | **123,597** |
| 2026-12-29 | **123,591** |

### 6.3 slow-cooling search (self-found improvements)

- Engine: fleongg's open-source slow-cooling engine `gcg.cpp` (Apache-2.0), vendored in
  `vendor/slow_cooling/` and compiled to `bin_linux/anneal` in WSL (`scripts/build_linux.sh`).
- Batch schedule: 18 puzzles × 90 minutes per batch, 18 parallel threads
  (`scripts/slowcool_scheduler.py`, `scripts/slowcool_driver.py`).
- Start sources: current frontier programs; constructor starts (`starts.csv`, 68 puzzles ×
  several variants); **near-frontier alternatives** from the lineage banks (10,361 programs,
  all within +0..+9 of the frontier; filtered to ≤ frontier+12).
- Every returned program is replayed and validated; a shorter one is merged and submitted automatically.

Self-found improvements that entered the submission include:

| Puzzle | Before → After |
|---|---:|
| `scored_0217` | 206 → 205 |
| `scored_0375` | 189 → 188 |
| `scored_0179` | 189 → 186 |
| `scored_0847` | 161 → 160 |
| `scored_0417` | 160 → 159 |
| `scored_0114` | 158 → 156 |
| `scored_0012` | 166 → 164 |

(plus further validated gains from subsequent slow-cooling rounds.)

### 6.4 Other methods tried — negative results

- value-set LNS (`lns.cpp`), triwalk and hyperwalk engines: no net improvement at the frontier in our sweeps;
- exhaustive "add 1 new value, remove ≥ 2 old values" deletion audit: 0 net reductions
  (only 2 equal-length plateau moves);
- hidden-base group injection, cross-program value-set recombination, six-step square-shortcut scan:
  0 improvements;
- CP-SAT value-set optimization: infeasible at K=250 on tested puzzles, timeout at K=800: 0 improvements;
- structure notes: on the frontier 999/1000 programs have no duplicate instruction, and 158/242
  `independent` puzzles touch the 48-register wall — so a better solution needs new values plus a valid schedule.

## 7. Reproduce and keep improving

```bash
git clone git@github.com:zikuanqi/Santa-2026-The-Elf-Calculator.git
cd Santa-2026-The-Elf-Calculator
# download competition data into data/ via the Kaggle API, then:
python scripts/discover_datasets.py      # discover/download updated public datasets
python scripts/pull_kernels.py           # pull recent public notebook outputs
python scripts/merge_public.py           # validate all + per-puzzle minimum
python scripts/refresh_only.py 72 900    # persistent refresh + auto-submit loop
python scripts/slowcool_scheduler.py --hours 72 --secs 5400 --batch 18 --threads 18 \\
       --cfg anneal.cfg --cycle frontier,bank,frontier,starts
```

- Engine build (WSL/Linux): `bash scripts/build_linux.sh`
- Guides: `docs/how_to_modify.md` (Chinese), `docs/how_to_modify_en.md` (English)
- Analysis notes: `docs/analysis.md`, `docs/analysis_en.md`

## 8. Credits and license

- **Our code / this solution:** Apache-2.0.
- **slow-cooling engine:** fleongg — `santa-2026-slow-cooling-engine-and-programs` (Apache-2.0).
- **Public program sources (not exhaustive):** ishankarnick frontier programs; alexchilton Rudolph programs;
  georgymamarin two-program lineages; xaxipirulazo frontier lineage bank; ozertuu SOTA portfolio;
  sefacicek46 hyperwalk programs; goodpjw2008 DAG-LNS / triwalk; Victor Barbarich value-set LNS;
  and many public notebooks whose CSV outputs were merged.
- **Competition data:** Kaggle / the competition host. It is used here via the competition source and is not redistributed.
- A full source/license list is in `NOTICE.md` in the GitHub repository.

*Thank you to everyone who published programs, engines, notebooks and analysis for this competition.*
"""))

nb = {
    "cells": cells,
    "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.11"},
        "kaggle": {"accelerator": "none", "dataSources": [], "isInternetEnabled": False,
                   "language": "python", "sourceType": "notebook"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}

nb_path = os.path.join(OUT_DIR, f"{NB_NAME}.ipynb")
with open(nb_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

meta = {
    "id": SLUG,
    "title": "Santa 2026 Latest Solution 123769 Walkthrough",
    "code_file": f"{NB_NAME}.ipynb",
    "language": "python",
    "kernel_type": "notebook",
    "is_private": False,
    "enable_gpu": False,
    "enable_tpu": False,
    "enable_internet": False,
    "dataset_sources": [DATASET],
    "competition_sources": ["santa-2026"],
    "kernel_sources": [],
    "model_sources": [],
}
with open(os.path.join(OUT_DIR, "kernel-metadata.json"), "w", encoding="utf-8") as f:
    json.dump(meta, f, ensure_ascii=False, indent=1)

print("wrote", nb_path, os.path.getsize(nb_path), "bytes,", len(cells), "cells")
print("wrote kernel-metadata.json")
