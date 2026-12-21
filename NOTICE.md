# NOTICE — third-party sources and licenses

This repository contains original code (Apache-2.0, see `LICENSE`) plus vendored engine sources
from public Kaggle work (under `vendor/`), redistributed under their original licenses.
本项目代码采用 Apache-2.0 许可证（见 `LICENSE`）；`vendor/` 中为再分发的公开 Kaggle 引擎源码，沿用原始许可证。

## Vendored engine sources (`vendor/`)

| Path | What | Author / source | License |
|---|---|---|---|
| `vendor/slow_cooling/` | slow-cooling engine `gcg.cpp` + headers, `anneal.cfg`, `reheat.cfg`, `starts.csv` | `fleongg` (fle3n), Kaggle dataset `fleongg/santa-2026-slow-cooling-engine-and-programs` | Apache-2.0 (see `vendor/slow_cooling/LICENSE`) |
| `vendor/lns/lns.cpp` | value-set LNS engine (`lns.cpp` v3) | Victor Barbarich (`viktorbarbarich`), published in `leoprovorov/engine-race-triwalk-vs-value-set-lns` | Apache-2.0 |
| `vendor/triwalk/triwalk.cpp` | triwalk engine | `goodpjw2008`, Kaggle dataset `goodpjw2008/santa-2026-dag-lns-programs` | Apache-2.0 |
| `vendor/hyperwalk/hyperwalk.cpp`, `vendor/hyperwalk/rb_wrs.cpp` | HYPERWALK / RB-WRS engines | `sefacicek46`, Kaggle dataset `sefacicek46/santa-2026-hyperwalk-programs-127988` | Apache-2.0 |

## Public datasets / notebooks used by the pipeline (not redistributed here)

The pipeline can download and merge public program collections. Major sources include:

- `ishankarnick/santa-2026-frontier-programs` (Apache-2.0)
- `alexchilton/santa-2026-rudolph-programs` (CC0-1.0)
- `georgymamarin/santa-2026-two-program-lineages`
- `ozertuu/santa-2026-sota-portfolio-programs` (Apache-2.0)
- `evgendvorkin/santa-2026-arithmetic-program-atlas` (Apache-2.0)
- `goodpjw2008/santa-2026-dag-lns-programs` (Apache-2.0)
- `leoprovorov/santa-2026-ice-and-fire-programs`
- `sefacicek46/santa-2026-hyperwalk-programs-127988` (Apache-2.0)
- `viktorbarbarich/santa-2026-value-graph-lns-programs`
- `fleongg/santa-2026-slow-cooling-engine-and-programs` (Apache-2.0)
- `raunakdey07/santa-2026-solver` (Apache-2.0)
- `zhurunda/santa-2026-verified-frontier-programs` (CC0-1.0)
- public notebooks such as `kirilltym/124-518-find-a-shortcut-from-scratch-on-cpu`,
  `goodpjw2008/santa-2026-deep-rebuild-annealing-*`, `minoriendou/*`, `leoprovorov/*`

The tool `1234567890206h/santa-2026-tools` (Apache-2.0) and its hidden-base detection logic were
used as reference; see `scripts/base_lib.py`.

## Competition data

`data/` (`puzzles.csv`, `practice_puzzles.csv`, `sample_submission.csv`) is provided by Kaggle /
the competition host and is **not** included in this repository. Download it via the Kaggle API
after accepting the competition rules:

```powershell
kaggle competitions download -c santa-2026 -p data
# then extract santa-2026.zip into data/
```

## Programs in `submission.csv`

The programs in `submission.csv` are a per-puzzle best-of merge of public programs (Apache-2.0 /
CC0-1.0 where stated by their authors) and our validated merges. Original authorship is tracked in
the public source datasets above; see `credits.csv` in
`fleongg/santa-2026-slow-cooling-engine-and-programs` and `sources.csv` in
`ishankarnick/santa-2026-frontier-programs` for per-puzzle credits.
