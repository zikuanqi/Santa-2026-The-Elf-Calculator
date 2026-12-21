# Santa 2026 - The Elf Calculator（Kaggle）本地工作区

比赛：<https://www.kaggle.com/competitions/santa-2026/overview>
截止：2027-01-28（UTC 23:59），当前阶段：已提交、持续可改进。

## 当前成绩（2026-12-21 12:16 UTC 排行榜快照，分数更新至 19:41 UTC）

| 项目 | 数值 |
|---|---:|
| 最佳提交分数（0.5% 位） | **124,161** |
| 提交编号 | 60217368（`submission.csv`） |
| 排行榜名次（按该快照估算） | 约 644 / 6,910（约前 9.3%，铜牌区边界） |
| 前 5% 门槛 | 124,090 |
| 前 2% 门槛 | 123,765 |
| 第 1 名 | 119,366 |
| sample_submission 基线 | 1,490,379 |

说明：比赛只有公开/私有同一榜单（无 public/private 切分），分数为 1000 题的总指令数，越低越好。并列分数按提交时间排序，越早提交越有利。2026-12-16 持续优化器自动捕获公开前沿刷新：124,457 → 124,449 → 124,448 → 124,447 → 124,446 → 124,445；12-17 到 124,430；12-19 到 124,307 → 124,221 → 124,213；12-20 到 124,184；12-21 刷新守护自动提交 124,169（ref 60188635）→ **124,161**（ref 60217368）。

最终文件 `submission.csv` 已通过本地全量校验：1000 行、0 个非法程序、总分 124,161、单题最多 265 条指令、单元最大 3,739 字节（限制 4,096 条 / 128 KiB）。

> 想自己改代码？请看 [docs/how_to_modify.md](docs/how_to_modify.md)：里面按“想改什么 → 看哪个文件”列出了全部入口、常用命令和注意事项。

## 比赛规则速览

- 每道题给定 `starting_values`（占寄存器 0..k-1）、`targets`、`value_limit`，固定 48 个寄存器（`registers`）。
- 每条指令 `["op", i, j, d]`：`op ∈ {+,-,*,/}`，读寄存器 `i,j`（可相同，且先读后写），结果写入 `d`。
- 结果必须为正整数且不超过 `value_limit`；减法要求 `a > b`；除法必须整除。
- 目标只要求在任意时刻出现在任意寄存器中（含初值）。
- 分数 = 所有题程序指令总数。非法程序整份提交被拒，没有部分分。
- 每份提交需覆盖 `scored_0001`..`scored_1000`，共 1000 行、两列 `id,program`，`program` 是 JSON 数组。
- 本题没有代码提交要求，直接提交 CSV；每天最多 100 次提交。

## 目录结构

```
D:\kaggle\santa_2026\
├─ data\                    官方数据（puzzles.csv / practice_puzzles.csv / sample_submission.csv）
├─ submission.csv           当前最佳提交（= 已提交的 submission_merge.csv）
├─ submission_merge.csv     公开程序合并 + 本地校验后的结果
├─ kaggle_page_*.md         从 Kaggle pages API 抓取的比赛说明/规则/数据/评测页
├─ topics\                  讨论区帖子快照（含关键方法论）
├─ public\                  下载的公开数据集/notebook 输出（见下方致谢）
├─ public\kernels\          最近公开 notebook 的 CSV 输出
├─ public\kernel_src\       部分改进来源 notebook 源码（转文本）
├─ external\santa-2026-tools 公开工具仓库（隐藏基数检测、合并、triwalk runner）
├─ scripts\                 本项目的全部脚本
├─ bin_linux\               WSL 内编译的 C++ 求解/优化引擎
├─ work\                    搜索中间结果（best.csv、引擎日志）
├─ merge_lengths.json       合并后每题长度
├─ base_detect_scored.json  隐藏基数检测结果
├─ kernel_pull_state.json   notebook 输出拉取状态
└─ leaderboard_extracted\   排行榜快照 CSV
```

## 脚本说明

| 脚本 | 作用 |
|---|---|
| `scripts/elfcore.py` | 精确 referee：重放程序、校验全部规则、计算分数、读写提交 CSV |
| `scripts/fetch_pages.py` | 通过 Kaggle pages API 抓取比赛页面到 markdown |
| `scripts/analyze.py` | 数据统计 + 验证 sample_submission（1,490,379 条指令） |
| `scripts/download_public.py` | 批量下载公开数据集到 `public/` |
| `scripts/pull_kernels.py` | 拉取最近公开 notebook 的 CSV 输出（`kaggle kernels output`） |
| `scripts/merge_public.py` | 扫描 `public/**/*.csv`，逐题校验并保留最短有效程序，写 `submission_merge.csv` |
| `scripts/base_lib.py` + `base_stats.py` + `base_case.py` | 隐藏基数 `T = qB + r` 检测（continued fraction + GCD）与案例查看 |
| `scripts/structure.py` | 生成器家族/目标结构探索（小差值、基数候选等） |
| `scripts/recipe_analyze.py` / `dump_dag.py` | 分析前沿程序中目标如何闭合、打印程序 DAG |
| `scripts/engine_driver.py` | 并行跑 C++ 引擎、校验、合并改进、断点续写 `work/best.csv` |
| `scripts/build_linux.sh` | 在 WSL Ubuntu 24.04 下用 g++ 13 编译引擎（MinGW 9 不支持 `__int128`） |
| `scripts/submit_alt.py` | 绕过 `www.googleapis.com` 不可达的提交通道（改用 `storage.googleapis.com` 上传） |
| `scripts/submit_direct.py` | 原始 SDK 提交流程（诊断用，本机网络会卡在上传） |
| `scripts/validate_submission.py` | 独立的全量格式/规则校验（IDs、行数、指令数、单元字节数、重放） |
| `scripts/finalize.py` | 把 `work/best.csv` 纳入合并、校验、仅在严格更低时自动提交并更新 `submissions.json` |
| `scripts/elffunctions.py` | 隐藏基数注入 + bitset 删除测试的可行性实验 |
| `scripts/scan_redundancy.py` | 扫描前沿程序的重复计算/死值等浪费 |
| `scripts/oneadd_search.py` | 全量检验“注入 1 个新值、净删 ≥2 个旧值”是否存在 |
| `scripts/base_set_search.py` | 隐藏基数集合注入（B + 小乘数/残差 + kB）审计 |
| `scripts/lns_driver.py` | 驱动公开 value-set LNS 引擎（`lns.cpp` v3，cut-cone + regrow） |
| `scripts/build_program.py` | 值集合 → 48 寄存器合法程序的随机贪心调度器 |
| `scripts/plateau_build.py` | 等长平台移动（换 1 个新值、删 1 个旧值）构造备选程序 |
| `scripts/cpsat_search.py` | OR-Tools CP-SAT 值集合优化原型（含无环秩约束） |
| `scripts/refresh_watch.py` | 定时刷新公开前沿、校验并在更优时自动提交的守护脚本 |
| `scripts/refresh_only.py` | 长时间刷新守护：discover 新数据集 + 拉取 notebook 输出 + 合并校验 + 严格更优自动提交 |
| `scripts/slowcool_driver.py` | 驱动 fleongg slow-cooling 引擎（gcg.cpp），支持从前沿程序或 starts.csv 构造起点出发 |
| `scripts/slowcool_scheduler.py` | slow-cooling 常驻调度器：交替用构造起点/前沿起点连续跑长冷却批次 |
| `scripts/discover_datasets.py` | 自动发现并下载最近更新的 santa-2026 公开数据集 |
| `scripts/continuous_optimizer.py` | 长时间无人值守优化器：刷新公开前沿 + 新数据发现 + 对变动题做 shortcut/LNS 定向搜索 + 轮换引擎分片搜索，严格更优即自动提交 |

## 复现当前结果

```powershell
cd D:\kaggle\santa_2026
python scripts\merge_public.py          # 重新合并并全量校验，当前应输出 124449
python scripts\submit_alt.py submission_merge.csv "public frontier merge, verified"
```

WSL 引擎（可选，用于继续搜索改进）：

```powershell
wsl -d Ubuntu-24.04 -- bash /mnt/d/kaggle/santa_2026/scripts/build_linux.sh
python scripts\engine_driver.py --engine hyperwalk --secs 12 --workers 18
python scripts\engine_driver.py --engine triwalk   --secs 12 --workers 18
```

## 方法论与关键发现

1. **数据**：1000 道计分题每题 28–32 个目标（共 26,898 个新目标，即理论下界）；每题目标准上是某个随机算术 DAG 的输出，目标常出现为“大锚点 ±/× 小偏移/乘数”的结构。
2. **生成器家族**（练习集标注）：`independent / shared / multiplicative / mixed / tiny`。`multiplicative/shared` 的目标有大量小差值或公倍数关系；`independent` 几乎没有。计分集上 family 分布约为 shared 369、independent 242、mixed 226、multiplicative 147、tiny 16。
3. **隐藏基数**：很多目标可写成 `t = q·B + r`（`q` 可达数千，`r` 很小）。用 continued fraction + GCD 在 656 题检测到基数，其中 517 题至少有一个基数（或 `kB, k≤16`）未出现在当前最好程序中（复现了公开结论）。这是公开前沿“局部饱和”后仍值得尝试的方向。
4. **公开前沿合并**：下载 10+ 个公开程序库/notebook 输出，逐题精确重放校验后取最短，达到 124,457；2026-12-16 早上刷新到 124,449（与公开前沿一致）。
5. **局部搜索**：项目内置 triwalk / hyperwalk / mega_lns / rb_wrs / co_beam / elf_lns / elf_helper_elim / elf_solver / elfopt 等公开 Apache-2.0 引擎的批量驱动；社区公开报告表明这些引擎在 124,457 前沿上已基本饱和（数百 CPU 小时 0 改进），因此本项目把它们作为持续后台搜索/验证闭环，而非主要提升来源。
6. **精确性验证**：任何改进都先用 `elfcore.simulate` 重放，满足 48 寄存器、值域、整除、减法、目标覆盖后才合并；合并文件每次全量复核，保证不会因为一个坏程序导致整份提交被拒。

### 已验证的负结果（避免重复投入）

- 拉取并合并最近 73 个公开 notebook 输出（含多个 12-15 当日运行的 frontier fork）后仍是 124,457。
- hyperwalk 引擎对全部 1000 题各跑 12 秒（18 并发、1000 次运行、0 错误）→ 0 改进。这与公开社区“前沿上数百 CPU 小时 0 改进”的报告一致。
- 对 517 道“缺失隐藏基数”的题做“注入单个基数 B 后 bitset 删除测试” → 0 个能让值集合净缩小的候选（`scripts/elffunctions.py`）。
- 前沿程序中仅 scored_0450 有 1 次重复计算（受 48 寄存器调度限制），无死指令。
- 2026-12-16：value-set LNS 引擎对全部 1000 题各 12 秒（1000 次运行）→ 0 改进；对最近 7 天变动过的 288 题各 30 秒的另一轮同样 0 改进。
- 2026-12-16：`oneadd_search.py` 全量检验“加 1 个新值、删 ≥2 个旧值” → 仅 2 个等长平台移动（scored_0355、scored_0879，新值分别为 13792、8），无净缩短。
- 2026-12-16：`base_set_search.py` 检验隐藏基数 B + 小乘数/残差 + kB 的集合注入 → 0 命中。
- 2026-12-16：候选新值分析显示，单步“非平凡帮助”基本只来自 `2w ∈ V` 与 `w² ∈ V` 这类 w，说明普通单新值操作空间已耗尽，突破需要多新值/全局重构。
- 2026-12-16：公开 `shortcut.py`（kirilltym 的六步平方捷径搜索 + exact 调度器，先在 seed0581 上复现 238→237）全量 1000 题扫描 → 0 改进。
- 2026-12-16：CP-SAT 值集合模型（值域 = V0 + top-250 关系候选 + 隐藏基数，无环秩约束，硬约束严格更短；人工多 1 条指令的 sanity 用例能 15 秒内恢复更短解）在最近 7 天变动过的 288 题上每题 20 秒 → 0 改进。
- 2026-12-16：`union_recombine.py` 把当前前沿与历史/备选公开程序（bank、improvements、历史快照等）的值集合并再做 bitset 审计与闭包 → 0 改进（与公开“重组无更短拼接”的结论一致）。
- 2026-12-16：LNS 引擎对 380 道高潜力题（高 slack / at_wall / 7 天内变动）各 60 秒 → 0 改进；triwalk 同 380 题各 45 秒 → 0 改进。
- 2026-12-16：CP-SAT（K=250 候选值域）在两道高 slack 题上直接证明值域内无更短解（INFEASIBLE）；把 K 提到 800 后模型变大（约 800 候选、1.27 万条配方），40 秒内未找到解（UNKNOWN）。
- 2026-12-17：对新变化的 25 题补跑 one-add / 隐藏基数集合 / 跨程序值集重组精确检验 → 0；triwalk、hyperwalk、LNS 各 60 秒定向搜索 → 0；CP-SAT K=800 在 8 道 at_wall 高 slack 题上每题 120 秒 → 0。已把公开 SNIPER 流水线的几何退火配置（`--pu0`/`--pu1`/`--cycles` 等）加入 `engine_driver.py` 让持续优化器轮换使用。

## 继续改进的建议

**无人值守持续优化（当前推荐）**：`python scripts\continuous_optimizer.py --hours 12 --interval 900 --search-secs 15 --workers 18 --shards 8`
——每 15 分钟自动发现并下载更新的公开数据集/notebook 输出、重建并校验合并、严格更优时提交；对刚发生变化的题立即跑 `shortcut.py` 捷径扫描和短时 LNS；其余时间轮换 `lns` / `triwalk` / `hyperwalk` 引擎分片持续搜索。日志：`work/continuous.log`，状态：`submissions.json`，停止可结束对应 python 进程。

- **刷新公开源**：`pull_kernels.py` 拉取新 notebook 输出、`download_public.py` 更新数据集，然后 `merge_public.py`；社区每天仍有零星 1–3 条指令的改进，刷新是最稳定的提升方式，且能保证不劣于当前最好。
- **隐藏基数构造**：对 `base_detect_scored.json` 中“缺失基数”的题，尝试先用短链构造 B，再用 `t = qB + r` 改写多个目标；可用 `scripts/engine_driver.py` 或自研反向束搜索做种子。
- **目标子集重建**：参考公开思路（`public/kernel_src/kirilltym__…`、`minoriendou__rebuild`）——挑 2–6 个目标，用可用值池 + bitset 可达性测试是否能用更少指令重建，再重调度（注意 48 寄存器墙，`puzzle_stats.csv` 的 `at_wall` 标记了 222 题）。
- **更多算力**：本地 14 核/20 线程、无 GPU；可把 `engine_driver.py` 搬到多机或 Kaggle 笔记本并行；公开经验是“至少 30 倍时间才能判定一条路线无效”。
- **提交纪律**：每天 100 次上限；每次只提交经全量校验且总分严格更低的文件（`merge_public.py` 输出 + `elfcore` 复核后），并保留上一版最佳文件。

## 公开资源与许可（致谢）

比赛规则要求获奖方案代码开源（Apache 2.0 / CC BY 4.0）；本项目只使用公开数据与公开程序/代码，主要来源：

- `ishankarnick/santa-2026-frontier-programs`（Apache-2.0）、`alexchilton/santa-2026-rudolph-programs`（CC0）、`georgymamarin/santa-2026-two-program-lineages`、`ozertuu/santa-2026-sota-portfolio-programs`、`evgendvorkin/santa-2026-arithmetic-program-atlas`、`sefacicek46/santa-2026-hyperwalk-programs-127988`、`zhurunda/santa-2026-verified-frontier-programs`、`raunakdey07/santa-2026-solver`、`goodpjw2008/santa-2026-dag-lns-programs`、`leoprovorov/santa-2026-ice-and-fire-programs`、`viktorbarbarich/...`、`prvsiyan/santa-is-not-happy-programs`、`lucifer19/elf-calculator-x-ray-programs` 等。
- 公开工具仓库 `1234567890206h/santa-2026-tools`（Apache-2.0）以及 `public/kernel_src` 中记录的 notebook 源码。
- 论坛讨论（`topics/`）中的方法论，包括隐藏基数、值集合退火、bitset 强制值测试、重建目标子集等。

各数据文件内部保留原始作者与许可声明；获奖时需按规则整理并开源最终代码。
