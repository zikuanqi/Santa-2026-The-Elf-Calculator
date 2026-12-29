# Santa 2026 — The Elf Calculator (Kaggle)

**中文** | **[English](#english)**

Kaggle competition: <https://www.kaggle.com/competitions/santa-2026/overview>

**Kaggle 发布 / Published on Kaggle:**
[最新解法 Notebook / Latest solution walkthrough](https://www.kaggle.com/code/zikuanqi/santa-2026-latest-solution-123769-walkthrough) ·
[数据 Dataset (submission.csv, 123,769)](https://www.kaggle.com/datasets/zikuanqi/santa-2026-latest-solution-123769)

---

# 中文

## 项目简介

本仓库是 Kaggle 比赛 **Santa 2026 - The Elf Calculator** 的完整本地工作流、工具与经验记录：

- 精确的规则 referee（重放 / 合法性校验 / 计分）：`scripts/elfcore.py`
- 公开前沿程序的发现、下载、校验、合并与自动提交闭环
- 多种优化引擎的驱动与常驻调度器：
  - **slow-cooling**（fleongg 的 `gcg.cpp`，过去两天贡献了 57/84 次公开改进）
  - **value-set LNS**（Victor Barbarich 的 `lns.cpp`）
  - **triwalk / hyperwalk**（goodpjw2008 / sefacicek46）
- 一批精确分析与实验脚本（单值注入审计、隐藏基数检测、跨程序值集重组、CP-SAT、值集→程序构造器等）

当前成绩（会随公开前沿继续变化，以 Kaggle 为准）：

| 项目 | 数值 |
|---|---:|
| 最佳提交分数 | **123,591**（ref 60657953） |
| 排行榜快照（2026-12-29 09:12 UTC） | 8,042 队；第 1 名 118,117；前 5% 123,506；前 2% 122,930 |
| 我们的名次（按快照估算） | 约 904 / 8,042（前 11.2%） |
| 官方 sample_submission 基线 | 1,490,379 |

**分数规则**：1000 道题每个程序指令数之和，越低越好；每条指令（包括重复计算、冗余指令）都算 1 条；
只要有一道题非法（缺目标、除不尽、数值越界、寄存器越界等）整份提交被拒。每份提交需恰好 1000 行
`id,program`，每天最多提交 100 次。

## 快速开始（How to Start）

**前置条件**

- Windows 10/11 + Python 3.10+（开发环境：Anaconda Python 3.11）
- WSL2 + Ubuntu 24.04 + g++ 13（仅编译/运行 C++ 引擎时需要；Windows MinGW 9.2 不支持 `__int128`/`clock_gettime`）
- Kaggle CLI 及 API 凭证（`~/.kaggle/access_token`，或环境变量 `KAGGLE_USERNAME` / `KAGGLE_KEY`），并已接受比赛规则

**步骤**

```powershell
# 1) 克隆仓库
git clone git@github.com:zikuanqi/Santa-2026-The-Elf-Calculator.git
cd Santa-2026-The-Elf-Calculator

# 2) 下载比赛数据到 data/（不随仓库分发）
kaggle competitions download -c santa-2026 -p data
# 把 santa-2026.zip 解压到 data/，得到 data/puzzles.csv、practice_puzzles.csv、sample_submission.csv

# 3) Python 依赖（核心脚本只用标准库；分析/CP-SAT 需要以下包）
pip install -r requirements.txt

# 4) 校验当前提交（应输出 VALID 和 total_instructions）
python scripts\validate_submission.py submission.csv

# 5) 拉取并合并公开程序（会下载到 public/ 与 work/，已 gitignore）
python scripts\discover_datasets.py
python scripts\pull_kernels.py
python scripts\merge_public.py

# 6) 仅在严格更优时提交并更新 submissions.json
python scripts\finalize.py --submit --message "my new merge"

# 7) 启动长期守护（可选）
python scripts\refresh_only.py 72 900
python scripts\slowcool_scheduler.py --hours 72 --secs 5400 --batch 18 --threads 18 --cfg anneal.cfg
```

**编译引擎（WSL/Linux）**

```bash
cd /mnt/d/kaggle/santa_2026      # 换成你的仓库路径
bash scripts/build_linux.sh      # 从 vendor/（或 public/）编译 anneal、lns、triwalk、hyperwalk、rb_wrs 等
```

- 脚本自动根据自身位置推导项目根目录；也可用环境变量 `SANTA_ROOT` 指定根目录。
- 引擎默认使用 WSL 发行版 `Ubuntu-24.04`；可用环境变量 `WSL_DISTRO` 修改。
- `data/`、`public/`、`work/`、`bin_linux/` 是本地生成物，不在仓库中。

## 仓库结构

| 路径 | 内容 |
|---|---|
| `scripts/elfcore.py` | 精确 referee：重放程序、校验规则、计算分数、读写提交 CSV |
| `scripts/merge_public.py` | 扫描 `public/**/*.csv`（列 `id,program`），逐题校验并保留最短有效程序，写 `submission_merge.csv` |
| `scripts/validate_submission.py` | 独立全量校验（行数、ID、指令数、单元字节数、48 寄存器重放） |
| `scripts/finalize.py` | 合并 → 校验 → 仅严格更优时提交并更新 `submissions.json` |
| `scripts/submit_alt.py` | 提交通道（把上传 URL 主机改为 `storage.googleapis.com` 以绕过 `www.googleapis.com` 超时） |
| `scripts/discover_datasets.py` / `pull_kernels.py` / `download_public.py` | 公开数据集/notebook 输出发现与下载 |
| `scripts/refresh_only.py` | 长期刷新守护：定时发现下载 → 合并校验 → 更优自动提交 |
| `scripts/slowcool_driver.py` / `slowcool_scheduler.py` | slow-cooling 引擎驱动与 72 小时常驻批次调度 |
| `scripts/engine_driver.py` / `lns_driver.py` | triwalk/hyperwalk 与 value-set LNS 批量驱动 |
| `scripts/continuous_optimizer.py` / `refresh_watch.py` | 旧版一体化/刷新守护 |
| `scripts/oneadd_search.py` / `base_set_search.py` / `union_recombine.py` | 单新值删除审计、隐藏基数集合注入、跨程序值集重组 |
| `scripts/base_lib.py` / `cpsat_search2.py` / `shortcut_scan.py` / `build_program.py` | 隐藏基数检测、CP-SAT 值集合优化、平方捷径扫描、值集合→48 寄存器程序构造 |
| `scripts/build_linux.sh` | WSL/Linux 下一键编译 C++ 引擎 |
| `vendor/` | 再分发的 Apache-2.0 引擎源码（slow-cooling、LNS、triwalk、hyperwalk、rb_wrs） |
| `docs/analysis.md` / `docs/analysis_en.md` | 中文/英文分析与负结果记录 |
| `docs/how_to_modify.md` / `docs/how_to_modify_en.md` | 中文/英文代码修改与自定义指南 |
| `submission.csv` | 当前最佳提交参考 |
| `NOTICE.md` / `LICENSE` | 第三方来源与许可（Apache-2.0） |

## 如何优化（How to Optimize）

**核心思路**：公开前沿是不断前进的——每天都有新的公开程序/notebook 产出 1–3 条指令的改进。
因此最稳定的提升来自 **刷新 + 逐题取最短 + 校验 + 自动提交**；在此之上再用搜索引擎尝试
**自研改进**（在公开前沿上找到更短程序）。

### 1) 自动刷新公开前沿（最稳定）

```powershell
python scripts\discover_datasets.py      # 列出 santa-2026 相关数据集，下载最近更新（≤30MB、lastUpdated ≥ 阈值）
python scripts\pull_kernels.py           # 拉取最近运行的 notebook 的 CSV 输出
python scripts\merge_public.py           # 每题取最短并全量校验
python scripts\refresh_only.py 72 900    # 常驻：每 15 分钟一轮，严格更优自动提交
```

数据源写进 `discover_datasets.py`（时间/大小过滤）和 `pull_kernels.py`（时间窗口）里，可按需扩展。
关键公开源见 `NOTICE.md`。

### 2) slow-cooling 长冷却搜索（最有效的公开引擎）

- 引擎：`vendor/slow_cooling/gcg.cpp`（fleongg，Apache-2.0；编译产物 `bin_linux/anneal`）
- 驱动：`scripts/slowcool_driver.py`，支持三种起点：
  - `--start frontier`：当前前沿程序
  - `--start starts`：`vendor/slow_cooling/starts.csv` 的构造起点（68 题 × 多个起点变体，每题随机选一个）
  - `--start bank`：近前沿备选程序（合并 `public/santa-2026-two-program-lineages/bank.csv` 与 `public/santa-2026-frontier-lineage-bank/bank.csv`，共 10,361 个，均为当前前沿 +0..+9；按 ≤ 当前前沿 +12 过滤）
  - `--start both`（starts+bank）或 `all`（三者都试）
- 常驻调度：`scripts/slowcool_scheduler.py`，默认轮次循环 `frontier, bank, frontier, starts`（`--cycle` 可自定义；frontier 与 bank 起点都曾产出改进，starts 尚未产出）；
  每批 18 题 × 90 分钟（`--secs 5400`），18 并发；自动等待已有 anneal 进程结束；结果写入
  `work/best_slowcool.csv`，经校验后自动合并/提交。
- 经验：构造起点约比前沿高 12–15%，30 分钟冷却只能降到约 +6%；96 分钟冷却可追平部分题但很少超越。
  更推荐用 `bank` 近前沿起点（+0~+2）和更长冷却时间（可改 `--secs`）。

### 3) 其他公开引擎

- `scripts/engine_driver.py`：批量运行 triwalk / hyperwalk，配置在文件顶部 `CONFIGS`（含 SNIPER
  几何退火参数 `--pu0 --pu1 --cycles`）；支持 `--engine --secs --workers --ids --inp --out --seed`。
- `scripts/lns_driver.py`：value-set LNS 引擎（`bin_linux/lns`，`lns.cpp` v3）。

### 4) 精确分析 / 自研实验工具

- `oneadd_search.py`：检验“新增 1 个值、净删 ≥2 个旧值”的 bitset 删除审计（1000 题上曾只找到 2 个等长平台移动）。
- `base_lib.py` / `base_stats.py` / `base_case.py` / `base_set_search.py`：隐藏基数 `t = qB + r` 检测与集合注入审计。
- `union_recombine.py`：把历史/备选程序的值集合并后做删除审计。
- `cpsat_search2.py` / `cpsat_parallel.py`：OR-Tools CP-SAT 值集合优化（无环秩约束；K 控制候选值域）。
- `shortcut_scan.py`：批量跑 kirilltym 的六步平方捷径搜索（需要其 notebook 输出文件）。
- `build_program.py` / `plateau_build.py`：值集合 → 48 寄存器合法程序（随机贪心调度 + 寄存器分配）；等长平台移动构造。

### 5) 已验证的负结果（避免重复投入）

- hyperwalk / LNS / triwalk 短时搜索（12–60 秒/题，全量或重点题）：0 改进。
- “加 1 个新值、删 ≥2 个旧值”穷举审计：0 净缩短（仅 2 个等长平台移动）。
- 隐藏基数集合注入、跨程序值集重组、`shortcut.py` 全量扫描、CP-SAT（K=250 不可行 / K=800 超时）：0 改进。
- slow-cooling 从构造起点 30 分钟冷却：0；96 分钟可追平部分前沿题但未超越。

### 6) 进一步优化建议

1. 让 slow-cooling 使用更多 `bank` 近前沿起点 + 多 seed + 更长冷却（例如 `--secs 7200`/`--batch 9`）。
2. 把公开新出现的 notebook 方法（目标子集重建、register 调度器等）接入 `refresh_only.py` 的变化题定向搜索。
3. 研究 48 寄存器墙：用更强的调度器（如 kirilltym 的 `exact.cpp`）尝试把未知更短值集合排进寄存器。
4. 结合隐藏基数做从零构造（目前只做了审计，尚未证明有净收益）。
5. 关注官方规则与每日提交上限（100 次/天）；务必先校验再提交。

更详细的文件级修改指南见 [docs/how_to_modify.md](docs/how_to_modify.md)（英文版 [docs/how_to_modify_en.md](docs/how_to_modify_en.md)）。

## 许可与致谢

- 本项目代码采用 Apache-2.0（见 `LICENSE`）。
- `vendor/` 中的引擎源码来自公开 Kaggle 工作（fleongg、Victor Barbarich、goodpjw2008、sefacicek46），沿用各自 Apache-2.0 许可。
- 公开数据源、notebook 与作者列表见 [NOTICE.md](NOTICE.md)。
- 比赛数据（`data/`）由 Kaggle / 主办方提供，**不在本仓库中**；使用前请先接受比赛规则。

---

# English

## Overview

This repository is a complete local workflow, toolset and lab notebook for the Kaggle
competition **Santa 2026 - The Elf Calculator**:

- an exact referee that replays programs, checks every rule and computes the score (`scripts/elfcore.py`);
- an automated loop to discover, download, validate and merge public frontier programs, then
  submit only strict improvements;
- drivers and persistent schedulers for optimization engines:
  - **slow-cooling** (fleongg's `gcg.cpp`; 57 of 84 public moves in two days around Dec 17–19),
  - **value-set LNS** (Victor Barbarich's `lns.cpp`),
  - **triwalk / hyperwalk** (goodpjw2008 / sefacicek46);
- exact analysis helpers (single-value insertion audits, hidden-base detection, cross-program
  value-set recombination, CP-SAT, value-set → program builder, …).

Current result (moves with the public frontier; see Kaggle for live numbers):

| Item | Value |
|---|---:|
| Best submission | **123,591** (ref 60657953) |
| Leaderboard snapshot (2026-12-29 09:12 UTC) | 8,042 teams; 1st 118,117; top 5% 123,506; top 2% 122,930 |
| Our approximate rank | ~904 / 8,042 (top 11.2%) |
| Official sample_submission baseline | 1,490,379 |

**Scoring:** the score is the sum of instruction counts of all 1,000 programs (lower is better).
Every instruction counts, including redundant ones. A single invalid program (missing target,
non-exact division, value out of range, bad register, …) rejects the whole submission. A
submission is a CSV with 1000 rows `id,program`; at most 100 submissions per day.

## How to Start

**Prerequisites**

- Windows 10/11 + Python 3.10+ (developed with Anaconda Python 3.11).
- WSL2 + Ubuntu 24.04 + g++ 13 (only for building/running the C++ engines; MinGW 9.2 on Windows
  lacks `__int128` and `clock_gettime`).
- Kaggle CLI and API credentials (`~/.kaggle/access_token`, or env vars `KAGGLE_USERNAME` /
  `KAGGLE_KEY`), after accepting the competition rules.

**Steps**

```powershell
# 1) clone
git clone git@github.com:zikuanqi/Santa-2026-The-Elf-Calculator.git
cd Santa-2026-The-Elf-Calculator

# 2) download competition data into data/ (not redistributed in this repo)
kaggle competitions download -c santa-2026 -p data
# extract santa-2026.zip into data/: puzzles.csv, practice_puzzles.csv, sample_submission.csv

# 3) Python dependencies (core scripts use stdlib only; analysis/CP-SAT need these)
pip install -r requirements.txt

# 4) validate the bundled submission (should print VALID and total_instructions)
python scripts\validate_submission.py submission.csv

# 5) fetch and merge public programs (written under public/ and work/, gitignored)
python scripts\discover_datasets.py
python scripts\pull_kernels.py
python scripts\merge_public.py

# 6) submit only if strictly better; updates submissions.json
python scripts\finalize.py --submit --message "my new merge"

# 7) optional long-running daemons
python scripts\refresh_only.py 72 900
python scripts\slowcool_scheduler.py --hours 72 --secs 5400 --batch 18 --threads 18 --cfg anneal.cfg
```

**Build engines (WSL/Linux)**

```bash
cd /mnt/d/kaggle/santa_2026      # your checkout path
bash scripts/build_linux.sh      # builds anneal, lns, triwalk, hyperwalk, rb_wrs from vendor/ (or public/)
```

- Scripts locate the project root from their own path; override with env var `SANTA_ROOT`.
- The WSL distro defaults to `Ubuntu-24.04`; override with env var `WSL_DISTRO`.
- `data/`, `public/`, `work/`, `bin_linux/` are generated locally and are not committed.

## Repository Layout

| Path | Contents |
|---|---|
| `scripts/elfcore.py` | exact referee: replay, rule check, score, submission CSV I/O |
| `scripts/merge_public.py` | scans `public/**/*.csv` (`id,program`), validates every program, keeps the shortest per puzzle, writes `submission_merge.csv` |
| `scripts/validate_submission.py` | independent full validation (rows, ids, lengths, cell bytes, 48-register replay) |
| `scripts/finalize.py` | merge → validate → submit only if strictly better, updates `submissions.json` |
| `scripts/submit_alt.py` | upload helper (rewrites upload host to `storage.googleapis.com` to avoid `www.googleapis.com` timeouts) |
| `scripts/discover_datasets.py` / `pull_kernels.py` / `download_public.py` | public dataset / notebook-output discovery and download |
| `scripts/refresh_only.py` | refresh daemon: discover + pull + merge + auto-submit |
| `scripts/slowcool_driver.py` / `slowcool_scheduler.py` | slow-cooling driver and 72 h batch scheduler |
| `scripts/engine_driver.py` / `lns_driver.py` | triwalk/hyperwalk and value-set LNS batch drivers |
| `scripts/continuous_optimizer.py` / `refresh_watch.py` | earlier all-in-one / refresh daemons |
| `scripts/oneadd_search.py` / `base_set_search.py` / `union_recombine.py` | single-add deletion audit, hidden-base group injection, cross-program recombination |
| `scripts/base_lib.py` / `cpsat_search2.py` / `shortcut_scan.py` / `build_program.py` | hidden-base detection, CP-SAT value-set optimizer, shortcut scan, value-set → 48-register program builder |
| `scripts/build_linux.sh` | one-shot engine build in WSL/Linux |
| `vendor/` | redistributed Apache-2.0 engine sources (slow-cooling, LNS, triwalk, hyperwalk, rb_wrs) |
| `docs/analysis*.md`, `docs/how_to_modify*.md` | analysis notes and customization guides (Chinese / English) |
| `submission.csv` | current best submission (reference) |
| `NOTICE.md` / `LICENSE` | third-party credits / Apache-2.0 license |

## How to Optimize

**Key idea:** the public frontier keeps moving — new public programs/notebooks add 1–3
instructions of improvement every day. The most reliable gains come from **refresh → per-puzzle
minimum → validate → auto-submit**; on top of that, run search engines to find *new* shorter
programs ourselves.

### 1) Refresh the public frontier (most reliable)

```powershell
python scripts\discover_datasets.py      # list santa-2026 datasets, download recently updated ones
python scripts\pull_kernels.py           # pull CSV outputs of recently run notebooks
python scripts\merge_public.py           # per-puzzle minimum + full validation
python scripts\refresh_only.py 72 900    # persistent: every 15 minutes, auto-submit only if strictly better
```

Sources are controlled by the filters in `discover_datasets.py` (date, size) and `pull_kernels.py`
(time window); extend them freely. Main public sources are listed in `NOTICE.md`.

### 2) Slow-cooling long search (strongest public engine)

- Engine: `vendor/slow_cooling/gcg.cpp` (fleongg, Apache-2.0; builds to `bin_linux/anneal`).
- Driver: `scripts/slowcool_driver.py` with start sources:
  - `--start frontier` — current frontier programs;
  - `--start starts` — constructor starts from `vendor/slow_cooling/starts.csv` (68 puzzles × several variants; one variant chosen randomly per job);
  - `--start bank` — near-frontier alternatives merged from `public/santa-2026-two-program-lineages/bank.csv` and `public/santa-2026-frontier-lineage-bank/bank.csv` (10,361 programs, all within +0..+9 of the current frontier; filtered to ≤ current frontier + 12);
  - `--start both` (starts+bank) or `all` (all three).
- Persistent scheduler: `scripts/slowcool_scheduler.py` cycles `frontier, bank, frontier, starts` (override with `--cycle`; both frontier and bank starts have produced improvements so far, starts has not yet)
  batches (18 puzzles × 90 minutes each, 18 parallel threads), waits for any running `anneal`
  process, validates results and merges/submits strict improvements (`work/best_slowcool.csv`).
- Experience: constructor starts sit ~12–15% above the frontier; 30-minute cooling reaches ~+6%;
  96-minute cooling ties the frontier on a couple of puzzles but rarely beats it. Prefer `bank`
  near-frontier starts (+0..+2) and longer cooling (`--secs 7200`, smaller `--batch`).

### 3) Other public engines

- `scripts/engine_driver.py`: batches of triwalk / hyperwalk with configurations in `CONFIGS`
  (including the SNIPER geometric-annealing flags `--pu0 --pu1 --cycles`); options
  `--engine --secs --workers --ids --inp --out --seed`.
- `scripts/lns_driver.py`: value-set LNS engine (`bin_linux/lns`, `lns.cpp` v3).

### 4) Exact analysis / research helpers

- `oneadd_search.py`: exhaustive “add 1 new value, remove ≥2 old values” bitset deletion audit.
- `base_lib.py` / `base_stats.py` / `base_case.py` / `base_set_search.py`: hidden bases `t = qB + r`.
- `union_recombine.py`: union of value sets from current + historical/alternative programs, then audit.
- `cpsat_search2.py` / `cpsat_parallel.py`: OR-Tools CP-SAT value-set optimization (acyclic rank
  constraints; `K` controls candidate-universe size).
- `shortcut_scan.py`: batch six-step square-shortcut search (needs kirilltym's notebook outputs).
- `build_program.py` / `plateau_build.py`: value set → valid 48-register program (randomized greedy
  schedule + register allocation); equal-length plateau moves.

### 5) Verified negative results (don't repeat)

- hyperwalk / LNS / triwalk short runs (12–60 s per puzzle, all or priority puzzles): 0 improvements.
- Exhaustive “add 1 new value, remove ≥2 old values”: 0 net reductions (2 equal-length plateau moves).
- Hidden-base group injection, cross-program recombination, `shortcut.py` scan, CP-SAT
  (K=250 infeasible / K=800 timeout): 0 improvements.
- Slow-cooling from constructor starts for 30 minutes: 0; 96 minutes ties some puzzles but does not beat them.

### 6) Next ideas

1. Feed slow-cooling more `bank` near-frontier starts, more seeds and longer cooling (`--secs 7200`).
2. Integrate newly appearing public notebook methods (target-subset cone rebuild, register
   schedulers) into the “changed puzzles” targeted searches of `refresh_only.py`.
3. Attack the 48-register wall with a stronger scheduler (e.g. kirilltym's `exact.cpp`) to schedule
   potentially shorter value sets.
4. Try base-first construction from hidden bases (so far only audited, not yet shown profitable).
5. Mind the 100-submissions-per-day limit; always validate before submitting.

See [docs/how_to_modify_en.md](docs/how_to_modify_en.md) (Chinese: [docs/how_to_modify.md](docs/how_to_modify.md))
for a file-by-file customization guide.

## License & Credits

- Our code is Apache-2.0 (see `LICENSE`).
- Engine sources under `vendor/` come from public Kaggle work (fleongg, Victor Barbarich,
  goodpjw2008, sefacicek46) under their original Apache-2.0 licenses.
- Public data sources, notebooks and authors are listed in [NOTICE.md](NOTICE.md).
- Competition data (`data/`) is provided by Kaggle/the host and is **not** included in this
  repository; accept the competition rules before downloading it.
