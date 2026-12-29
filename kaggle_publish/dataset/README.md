# Santa 2026 — Latest Solution (123,591 instructions)

Data for the Kaggle competition **Santa 2026 - The Elf Calculator**
(<https://www.kaggle.com/competitions/santa-2026/overview>).

| File | Contents |
|---|---|
| `submission.csv` | 1,000 rows (`id,program`), total **123,591** instructions |
| `submission_info.json` | score, submission ref, date and snapshot figures |
| `README.md` | this file |

## Result

- **Score:** 123,591 (sum of instruction counts over the 1,000 scored puzzles; lower is better)
- **Submitted:** 2026-12-29 17:10:53 UTC, Kaggle ref `60657953`
- **Leaderboard snapshot (2026-12-29 09:12 UTC):** 8,042 teams; 1st 118,117;
  top 5% 123,506; top 2% 122,930; our approximate rank ~904 (top ~11.2%)
- **Verified:** replayed with an exact referee: 1,000/1,000 programs valid, 0 errors.

## How it was built

1. **Exact referee** (`elfcore.py`): replays each program with the official rules
   (48 registers, positive integers ≤ `value_limit`, exact division, positive subtraction,
   every target produced at some point).
2. **Public frontier refresh loop:** every 15 minutes, discover newly updated public
   datasets and notebook outputs, validate every program, and take the per-puzzle shortest
   program. Submit only if the total is strictly lower.
3. **slow-cooling search:** the open-source slow-cooling engine (`gcg.cpp`, Apache-2.0,
   by `fleongg`) run for 90 minutes × 18 puzzles per batch, starting from the current
   frontier programs, constructor starts and near-frontier alternatives (lineage bank).
   Self-found improvements include: `scored_0217` 206→205, `scored_0375` 189→188,
   `scored_0179` 189→186, `scored_0847` 161→160, `scored_0417` 160→159,
   `scored_0114` 158→156, `scored_0012` 166→164, plus further validated gains.
4. **Other engines / exact audits** (value-set LNS, triwalk, hyperwalk, one-add deletion
   audit, hidden-base injection, cross-program recombination, CP-SAT): no net improvement
   at the current frontier — documented as negative results in the repository.

## Companion notebook

<https://www.kaggle.com/code/zikuanqi/santa-2026-latest-solution-123769-walkthrough> — loads
this dataset, runs a self-contained exact referee over all 1,000 puzzles, recomputes the
123,769 score, prints statistics and writes `submission.csv`.

## Full pipeline, engines and documentation

GitHub: <https://github.com/zikuanqi/Santa-2026-The-Elf-Calculator>

- `scripts/elfcore.py`, `scripts/merge_public.py`, `scripts/refresh_only.py`
- `scripts/slowcool_driver.py`, `scripts/slowcool_scheduler.py`
- `vendor/slow_cooling/` (gcg.cpp), `vendor/lns/`, `vendor/triwalk/`, `vendor/hyperwalk/`
- `docs/analysis.md`, `docs/analysis_en.md`, `docs/how_to_modify.md`, `docs/how_to_modify_en.md`

## License & credits

- License: Apache-2.0.
- Programs are a per-puzzle minimum merge of public Kaggle programs published under
  Apache-2.0 / CC0-1.0 (see the `NOTICE.md` in the GitHub repository for the source list).
- Competition data (`puzzles.csv`) is provided by Kaggle and is **not** included here;
  it is available from the competition page after accepting the rules.
