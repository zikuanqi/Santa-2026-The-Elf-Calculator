# Santa 2026 项目代码修改指南

本文件回答：**要改某类逻辑，应该看/改文件夹中的哪些文件**。
项目根目录：`D:\kaggle\santa_2026`。

## 0. 30 秒快速定位

| 你想改什么 | 先看这个文件 |
|---|---|
| 当前成绩、提交状态 | `submissions.json`、`submission.csv`、`submission_merge.csv` |
| 验证规则 / 分数计算 | `scripts/elfcore.py`（重放与合法性校验） |
| 提交上传（网络问题） | `scripts/submit_alt.py`；提交流程封装在 `scripts/finalize.py` |
| 合并公开程序 | `scripts/merge_public.py` |
| 下载/发现公开数据 | `scripts/discover_datasets.py`、`scripts/pull_kernels.py`、`scripts/download_public.py` |
| 长时间自动刷新 + 自动提交 | `scripts/refresh_only.py` |
| 优化搜索（slow-cooling） | `scripts/slowcool_driver.py`、`scripts/slowcool_scheduler.py` |
| 优化搜索（LNS / triwalk / hyperwalk） | `scripts/lns_driver.py`、`scripts/engine_driver.py` |
| 一体化旧版优化器 | `scripts/continuous_optimizer.py`、`scripts/refresh_watch.py` |
| 引擎源码本身 | 仓库内已随附：`vendor/slow_cooling/gcg.cpp`（slow-cooling）、`vendor/lns/lns.cpp`、`vendor/triwalk/triwalk.cpp`、`vendor/hyperwalk/hyperwalk.cpp`；更多公开引擎在下载后位于 `public/` |
| 引擎编译 | `scripts/build_linux.sh` 与 README 中的 WSL 编译命令 |
| 分析与实验脚本 | `scripts/oneadd_search.py`、`base_set_search.py`、`union_recombine.py`、`cpsat_search2.py`、`shortcut_scan.py` 等 |
| 运行日志与中间结果 | `work/*.log`、`work/*.csv`、`work/ids_*.txt` |
| 比赛页面/讨论快照 | `kaggle_page_*.md`、`topics/` |
| 公开数据集与 notebook 源码 | `public/`、`public/kernel_src/`、`public/method_outputs/` |

## 1. 核心文件说明

### 1.1 数据与提交
- `data/puzzles.csv`：1000 道计分题（只读输入）。
- `data/sample_submission.csv`：官方合法基线。
- `submission.csv`：**当前最佳提交文件**（由脚本生成，别手工改 JSON）。
- `submission_merge.csv`：公开数据 + 自有改进的合并候选。
- `submissions.json`：记录已提交最佳分数、ref、时间（`finalize.py` / `refresh_only.py` 自动更新）。
- `merge_lengths.json`：每题长度（调试用）。

### 1.2 验证与提交
- `scripts/elfcore.py`：精确 referee；`simulate(starts, limit, program, registers, targets)` 返回是否合法、步数等。要改规则理解就改这里，但**必须与官方规则一致**。
- `scripts/validate_submission.py`：全量检查 1000 行、ID、指令数上限、单元字节数、逐题重放；提交前必跑。
- `scripts/submit_alt.py`：上传提交。本机 `www.googleapis.com` 可能超时，脚本会把上传 URL 主机替换成 `storage.googleapis.com`，遇到上传失败重试即可。
- `scripts/finalize.py`：把 `work/best.csv` 纳入 `public/own_work/` → 重新合并 → 校验 → 仅当总分严格低于 `submissions.json` 时提交并更新状态。

### 1.3 公开数据抓取与合并
- `scripts/discover_datasets.py`：调用 `kaggle datasets list -s santa-2026 --sort-by updated`，自动下载最近更新（lastUpdated ≥ 2026-12-14、大小 ≤30MB）的数据集到 `public/<slug>/`；状态在 `dataset_watch_state.json`。要改过滤条件/大小上限就改这里。
- `scripts/pull_kernels.py`：拉取最近（按 `lastRunTime`）公开 notebook 的 CSV 输出到 `public/kernels/`；状态在 `kernel_pull_state.json`；`state[ref]["last"]` 用于判断是否更新。重跑/改时间窗口改这里的 `cutoff`。
- `scripts/download_public.py`：固定数据集列表下载器（`download_public.py <ref> ...`）。
- `scripts/merge_public.py`：扫描 `public/**/*.csv`（列含 `id` 和 `program`）→ 逐题用 `elfcore.simulate` 验证 → 每题保留最短 → 写 `submission_merge.csv`；同时打印 `MERGED TOTAL` 与 `bad: 0`。**加入新公开来源只需把程序 CSV 放到 `public/` 下任意子目录**。

### 1.4 持续运行守护
- `scripts/refresh_only.py`：用法 `python scripts\refresh_only.py 72 900`（运行 72 小时，每 900 秒一轮：discover → pull kernels → merge → 严格更优自动提交）。日志 `work/refresh_only.log`。
- `scripts/continuous_optimizer.py`：旧版一体化守护：刷新 + 对变化题跑 shortcut/LNS + 轮换引擎分片。参数 `--hours --interval --search-secs --workers --shards`。
- `scripts/refresh_watch.py`：旧版固定数据集刷新脚本。

### 1.5 优化引擎与驱动
- `scripts/slowcool_driver.py`：驱动 fleongg 的 slow-cooling 引擎（`bin_linux/anneal`）。
  - 主要参数：`--secs`（每个任务的冷却秒数）、`--seeds`、`--ids <文件>`、`--start {frontier,starts,bank,both,all}`（`bank` 合并 `public/santa-2026-two-program-lineages/bank.csv` 与 `public/santa-2026-frontier-lineage-bank/bank.csv` 的近前沿备选程序，并按 ≤ 当前前沿+12 过滤；`both`=starts+bank；`all`=三者都试）、`--threads`、`--cfg {anneal.cfg,reheat.cfg}`、`--out`。
  - 起点来源：`--start frontier` 用当前合并程序；`--start starts` 用 `public/santa-2026-slow-cooling-engine-and-programs/starts.csv` 的构造起点。
  - 任务文件写到 `work/slowcool_jobs.txt`，引擎输出写到 `work/slowcool_out.txt`，按 R 块解析、重放校验，只有更短才写入 `--out` 文件并调用 `merge_public.py` + `finalize.py --submit`。
  - 结果：`work/best_slowcool.csv`。
- `scripts/slowcool_scheduler.py`：常驻调度器。用法：`python scripts\slowcool_scheduler.py --hours 72 --secs 5400 --batch 18 --threads 18 --cfg anneal.cfg`。
  - 逻辑：若 WSL 里已有 `bin_linux/anneal` 在跑则等待；否则按 `--cycle`（默认 `frontier,bank,frontier,starts`）循环选一批题（starts 用 starts.csv 构造起点的 68 个题号，每个题随机挑一个起点变体；bank 用近前沿备选程序；frontier 用当前前沿程序；都按尝试次数轮换），调用 `slowcool_driver.py`。
  - 状态：`work/slowcool_sched_state.json`（每题尝试次数与轮次）；日志 `work/slowcool_scheduler.log`。
  - **要改批次大小、冷却时长、起点来源、cfg 轮换，主要改这个文件和启动参数**。
- `scripts/engine_driver.py`：批量跑 `hyperwalk` / `triwalk`（参数在文件顶部 `CONFIGS` 字典里）；支持 `--engine --secs --workers --ids --inp --out --seed --log`。
- `scripts/lns_driver.py`：批量跑 value-set LNS 引擎（`bin_linux/lns`），参数同上。
- `scripts/build_linux.sh`：在 WSL 里编译 triwalk/hyperwalk/rb_wrs/mega_lns/co_beam/elf_lns/elf_helper_elim/elf_solver/elfopt。
  slow-cooling 引擎编译命令：
  `wsl -d Ubuntu-24.04 -- bash -c "cd /mnt/d/kaggle/santa_2026/public/santa-2026-slow-cooling-engine-and-programs/engine && g++ -O3 -march=x86-64-v3 -std=c++20 -pthread gcg.cpp -o /mnt/d/kaggle/santa_2026/bin_linux/anneal"`
  注意：MinGW 的旧 g++ 9.2 不支持 `__int128`/`clock_gettime`，必须用 WSL 的 g++13。
- `scripts/run_slowcool_campaign.ps1`：固定的两批 slow-cooling 启动脚本（可复制改参数）。
- 二进制：`bin_linux/anneal`（slow-cooling）、`bin_linux/lns`、`bin_linux/triwalk`、`bin_linux/hyperwalk` 等。

### 1.6 精确分析/实验脚本（想自己探索新方法时看这些）
- `scripts/oneadd_search.py`：检验“加入 1 个新值、净删 ≥2 个旧值”的 bitset 删除审计。
- `scripts/base_lib.py` / `base_stats.py` / `base_case.py`：隐藏基数 `t = qB + r` 检测。
- `scripts/base_set_search.py`：把 B、小乘数、残差作为集合注入再审计。
- `scripts/union_recombine.py`：把历史/备选公开程序的值集合并后做删除审计。
- `scripts/cpsat_search.py` / `cpsat_search2.py` / `cpsat_parallel.py`：OR-Tools CP-SAT 值集合优化（需要 `pip install ortools`；K 控制候选值域大小）。
- `scripts/build_program.py`：值集合 → 48 寄存器程序（随机贪心拓扑 + 寄存器分配）；`scripts/plateau_build.py` 用它构造等长备选程序。
- `scripts/shortcut_scan.py`：批量调用 kirilltym 的 `shortcut.py`（六步平方捷径搜索）；问题可指定 `--ids`。
- `scripts/analyze.py`、`structure.py`、`recipe_analyze.py`、`dump_dag.py`、`scan_redundancy.py`、`priority_ids.py`、`count_*.py`：数据统计与题/程序结构分析。
- `scripts/fetch_pages.py`、`fetch_topics.py`、`show_topics.py`、`extract_engines.py`、`ipynb_to_text.py`：比赛页面/讨论/notebook 抓取与转换工具。
- `scripts/test_engine.py`：单题测试某引擎（如 `python scripts\test_engine.py triwalk scored_0004 5`）。

### 1.7 公开引擎与源码
- `vendor/slow_cooling/`：slow-cooling 引擎源码（`gcg.cpp` + `*.h` + `anneal.cfg` / `reheat.cfg`）与 `starts.csv`（188 行、68 个题号的构造起点）；下载公开数据集后 `public/santa-2026-slow-cooling-engine-and-programs/` 也含同样内容与实验数据。
- `public/santa-2026-dag-lns-programs/triwalk.cpp`、`public/santa-2026-hyperwalk-programs-127988/hyperwalk.cpp` 等：triwalk/hyperwalk/LNS 等引擎源码。
- `public/method_outputs/`：从公开 notebook 提取的引擎/工具（如 `engine_race_lns_cpp.cpp`、kirilltym 的 `shortcut.py`、`exact.cpp`、`quotient.cpp`、`bridges.cpp` 等）。
- `public/kernel_src/`：公开 notebook 源码转文本（可参考做法）。
- `public/kernels/`：拉取的 notebook CSV 输出（合并的来源）。

### 1.8 日志与中间文件（排障先看这些）
- `work/refresh_only.log`、`work/refresh_only_stdout.log`：刷新守护日志。
- `work/slowcool_scheduler.log`、`work/slowcool_scheduler_stdout.log`：调度器日志。
- `work/slowcool_campaign.log`、`work/slowcool_long_stdout.log`：直接启动的 slow-cooling 任务日志。
- `work/slowcool_out.txt`：引擎 R 块输出（会被覆盖，每次任务结束后由 driver 解析）。
- `work/continuous.log`：旧一体化优化器日志。
- `work/engine_*.csv`：各引擎改进记录（time, engine, id, before, after, secs, seed, cfg）。
- `work/ids_*.txt`：各优先级题单（slack、wall、recent、changed、slow-cooling 批次等）。
- `work/best_*.csv`、`work/own_best.csv`、`public/own_work/*.csv`：自有改进的中间提交文件。

## 2. 常见修改场景与改法

1. **调整自动刷新频率/时长**：改启动参数 `python scripts\refresh_only.py <小时> <秒>`；改数据过滤条件改 `discover_datasets.py` 中 `upd[:19] < "2026-12-14..."` 和 `size > 30_000_000`。
2. **调整 slow-cooling 搜索强度**：改 `slowcool_scheduler.py` 的 `--secs`（每任务冷却秒数）、`--batch`（每批题数，等于并行线程数时最整齐）、`--threads`、`--cfg`（`anneal.cfg` / `reheat.cfg`）。改“起点来源轮换”改 `main()` 中 `source = "starts" if rnd % 2 == 1 else "frontier"`。想加入新的起点程序：扩展 `slowcool_driver.load_starts()` 读取你自己的 CSV（列 `id,program`）。
3. **给 slow-cooling 换题/指定题**：把题号写入 `work/ids_xxx.txt`（每行一个 `scored_XXXX`），然后直接运行
   `python scripts\slowcool_driver.py --secs 3600 --seeds 1 --ids work\ids_xxx.txt --start frontier --threads 18 --cfg anneal.cfg --out work\best_slowcool.csv`。
4. **调 LNS / triwalk / hyperwalk 参数**：改 `engine_driver.py` 顶部 `CONFIGS`（已有 SNIPER 的几何退火配置）；或 `lns_driver.py` 的 `--secs/--workers/--seed`。改引擎源码后需要重新编译（`build_linux.sh` 或单独 g++）。
5. **改进/增加公开数据源**：把包含 `id,program` 列的新 CSV 放到 `public/<name>/`，再跑 `python scripts\merge_public.py`；或把新数据集/作者加进 `discover_datasets.py` 的过滤条件、`pull_kernels.py` 的时间窗口。
6. **改验证/提交流程**：改 `elfcore.py` 的规则或 `validate_submission.py` 的限制；上传问题改 `submit_alt.py`；自动提交策略改 `finalize.py`（以及 `refresh_only.py` 里的提交判断）。
7. **改自动优化流程**：`refresh_only.py`（刷新+提交）、`slowcool_scheduler.py`（slow-cooling 批次）、`continuous_optimizer.py`（刷新+轮换引擎+变化题搜索）。要加“新变化题自动跑某实验”，建议在 `continuous_optimizer.py` 的 `targeted search` 部分加调用，或复制一份新守护脚本。

## 3. 常用命令速查（PowerShell，根目录执行）

```powershell
cd D:\kaggle\santa_2026

# 校验当前提交（必须输出 VALID）
python scripts\validate_submission.py submission.csv

# 重新合并公开程序（打印 MERGED TOTAL 与 bad 数）
python scripts\merge_public.py

# 只在严格更优时提交（会更新 submissions.json）
python scripts\finalize.py --submit --message "manual refresh"

# 刷新一次（发现新数据集 + 拉 notebook + 合并）
python scripts\discover_datasets.py
python scripts\pull_kernels.py
python scripts\merge_public.py

# 启动刷新守护（72 小时，每 15 分钟一轮）
Start-Process python -ArgumentList "-u","-X","utf8","scripts\refresh_only.py","72","900" -WindowStyle Hidden

# 启动 slow-cooling 常驻调度器（72 小时；每批 18 题 × 90 分钟）
Start-Process python -ArgumentList "-u","-X","utf8","scripts\slowcool_scheduler.py","--hours","72","--secs","5400","--batch","18","--threads","18","--cfg","anneal.cfg" -WindowStyle Hidden

# 单题测试 slow-cooling（20 秒）
"scored_0008`nscored_0355" | Set-Content work\ids_test.txt
python scripts\slowcool_driver.py --secs 20 --ids work\ids_test.txt --start frontier --threads 2 --out work\best_sc_test.csv
```

WSL 编译 / 运行引擎：

```powershell
wsl -d Ubuntu-24.04 -- bash /mnt/d/kaggle/santa_2026/scripts/build_linux.sh
wsl -d Ubuntu-24.04 -- bash -c "cd /mnt/d/kaggle/santa_2026/public/santa-2026-slow-cooling-engine-and-programs/engine && g++ -O3 -march=x86-64-v3 -std=c++20 -pthread gcg.cpp -o /mnt/d/kaggle/santa_2026/bin_linux/anneal"
```

## 4. 注意事项

- **提交上限**：每天最多 100 次；只在 `validate_submission.py` 通过且总分严格更低时提交。
- **不要手改 `submission.csv` 的 JSON 内容**：改脚本重新生成；若手工改，务必先跑 `validate_submission.py`。
- **网络**：`www.googleapis.com` 上传偶尔超时，`submit_alt.py` 会自动改用 `storage.googleapis.com`；失败时重试一次（如 `python scripts\finalize.py --submit ...`）。Kaggle 在国内网络偶发不可达，恢复后运行刷新即可追回。
- **WSL**：引擎必须用 WSL 的 g++13 编译运行；Windows 的 MinGW 9.2 不支持 `__int128`。机器休眠会暂停守护进程，恢复后按上面命令重启。
- **许可**：代码/程序多来自公开 Apache-2.0 / CC0 来源，见 README 致谢；比赛规则要求获奖方案开源（Apache 2.0 / CC BY 4.0）。
- **不要删除** `public/` 下的下载数据与 `work/ids_*.txt` 题单，除非确认不再需要（合并/调度依赖它们）。
