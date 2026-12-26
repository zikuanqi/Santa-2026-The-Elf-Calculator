# How to Modify / Customize (English)

*Condensed English mirror of `docs/how_to_modify.md` (Chinese).*

Project root: the directory containing this `README.md` (auto-detected by scripts via
`__file__`; can be overridden with the environment variable `SANTA_ROOT`).

## 0. 30-second map

| Goal | Main files |
|---|---|
| current score / submission state | `submissions.json`, `submission.csv`, `submission_merge.csv` |
| rules / scoring / validation | `scripts/elfcore.py`, `scripts/validate_submission.py` |
| upload / auto-submit | `scripts/submit_alt.py`, `scripts/finalize.py` |
| merge public programs | `scripts/merge_public.py` |
| discover/download public data | `scripts/discover_datasets.py`, `scripts/pull_kernels.py`, `scripts/download_public.py` |
| long-running auto refresh + submit | `scripts/refresh_only.py` |
| slow-cooling search | `scripts/slowcool_driver.py`, `scripts/slowcool_scheduler.py` |
| LNS / triwalk / hyperwalk search | `scripts/lns_driver.py`, `scripts/engine_driver.py` |
| engine sources | `vendor/slow_cooling/gcg.cpp` (+headers, `anneal.cfg`, `reheat.cfg`, `starts.csv`), `vendor/lns/lns.cpp`, `vendor/triwalk/triwalk.cpp`, `vendor/hyperwalk/hyperwalk.cpp`, `vendor/hyperwalk/rb_wrs.cpp` (downloaded public datasets add more under `public/`) |
| build engines | `scripts/build_linux.sh` |
| exact analysis helpers | `scripts/oneadd_search.py`, `scripts/base_set_search.py`, `scripts/union_recombine.py`, `scripts/cpsat_search2.py`, `scripts/shortcut_scan.py`, `scripts/build_program.py`, `scripts/plateau_build.py` |
| logs / id lists / intermediate files | `work/*.log`, `work/ids_*.txt`, `work/best_*.csv` |

## 1. Core workflow

1. Download competition data into `data/` (`kaggle competitions download -c santa-2026 -p data`,
   then extract `santa-2026.zip`).
2. Fetch public programs: `python scripts/discover_datasets.py`,
   `python scripts/pull_kernels.py` (or `python scripts/download_public.py <dataset-ref> ...`).
3. Merge and validate: `python scripts/merge_public.py` (writes `submission_merge.csv`; every
   program is replayed with `scripts/elfcore.py`).
4. Submit only if strictly better:
   `python scripts/finalize.py --submit --message "..."` (updates `submissions.json`).
5. Keep improving:
   - `python scripts/refresh_only.py 72 900` — refresh loop every 900 s for 72 h;
   - `python scripts/slowcool_scheduler.py --hours 72 --secs 5400 --batch 18 --threads 18 --cfg anneal.cfg`.

## 2. Common modification recipes

- **Change refresh frequency/duration:** arguments of `refresh_only.py` (`hours interval`), or the
  filters in `discover_datasets.py` (date threshold, size cap) and the `cutoff` in `pull_kernels.py`.
- **Change slow-cooling strength:** `slowcool_scheduler.py` arguments `--secs` (cooling seconds per
  job), `--batch` (jobs per batch; set equal to `--threads`), `--threads`, `--cfg`
  (`anneal.cfg` / `reheat.cfg`), and `--cycle` (default `frontier,bank,frontier,starts`).
  Change the cycle to alter the start-source mix; `--frontier-every 0` disables frontier rounds.
- **Run slow-cooling on chosen puzzles:** put `scored_XXXX` ids (one per line) in
  `work/ids_xxx.txt`, then:
  `python scripts/slowcool_driver.py --secs 3600 --seeds 1 --ids work/ids_xxx.txt --start frontier --threads 18 --cfg anneal.cfg --out work/best_slowcool.csv`.
  Start sources: `frontier` (current programs), `starts` (constructor starts in
  `vendor/slow_cooling/starts.csv`, 68 puzzles × multiple variants), `bank` (near-frontier
  alternatives merged from `public/santa-2026-two-program-lineages/bank.csv` and
  `public/santa-2026-frontier-lineage-bank/bank.csv`, filtered to ≤ current frontier + 12), `both` = starts+bank,
  `all` = all three. Add your own starts by extending `load_starts()` to read a CSV with
  `id,program` columns.
- **Tune LNS / triwalk / hyperwalk:** `CONFIGS` at the top of `engine_driver.py` (see the
  SNIPER geometric-annealing configurations); `lns_driver.py` options `--secs/--workers/--seed`.
  After changing engine C++ sources in `vendor/`, rebuild with `bash scripts/build_linux.sh`
  inside WSL.
- **Add a public source:** put a CSV (columns `id`, `program`) anywhere under `public/<name>/`
  and run `python scripts/merge_public.py`; or extend the filters in `discover_datasets.py`.
- **Change validation / submission logic:** edit `elfcore.py` (rules), `validate_submission.py`
  (format/limits), `submit_alt.py` (upload host workaround), `finalize.py` (auto-submit policy).
- **Change the persistent optimizer:** `refresh_only.py` (refresh + submit),
  `slowcool_scheduler.py` (slow-cooling batches), `continuous_optimizer.py` (refresh + targeted
  searches on changed puzzles + rotating engines). For new "run experiment X on newly changed
  puzzles", add a call in the targeted-search block of `continuous_optimizer.py`.

## 3. Command cheat sheet (PowerShell, from repo root)

```powershell
python scripts\validate_submission.py submission.csv   # must print VALID
python scripts\merge_public.py                         # MERGED TOTAL ... bad: 0
python scripts\finalize.py --submit --message "manual refresh"
python scripts\discover_datasets.py
python scripts\pull_kernels.py
python scripts\refresh_only.py 72 900
python scripts\slowcool_scheduler.py --hours 72 --secs 5400 --batch 18 --threads 18 --cfg anneal.cfg

# pick a few puzzles and test slow-cooling for 20 s each
"scored_0008`nscored_0355" | Set-Content work\ids_test.txt
python scripts\slowcool_driver.py --secs 20 --ids work\ids_test.txt --start frontier --threads 2 --out work\best_sc_test.csv
```

Build engines (inside WSL):

```bash
cd /mnt/d/kaggle/santa_2026     # or your checkout path
bash scripts/build_linux.sh     # requires g++ >= 11 (C++17/20)
```

## 4. Notes

- At most 100 submissions per day; only submit after `validate_submission.py` passes and the total
  is strictly lower. Do not hand-edit program JSON in `submission.csv`; regenerate it with scripts.
- `submit_alt.py` changes the resumable upload host to `storage.googleapis.com` because
  `www.googleapis.com` can time out on some networks; simply retry on transient failures.
- Engines require WSL (Windows MinGW 9.2 lacks `__int128`, `clock_gettime`). Sleeping/hibernating
  the machine pauses detached daemons; restart them with the commands above after wake.
- Do not delete downloaded data under `public/` or the id lists under `work/` if you still need
  those sources; they are ignored by git.
- Licenses/credits: see `NOTICE.md`. Competition data is not redistributed in this repo.
