#!/usr/bin/env bash
# Build C++ engines inside WSL/Linux (requires g++ >= 11; g++ 13 recommended).
# Usage:  bash scripts/build_linux.sh      (from the repository root, or anywhere)
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1
mkdir -p bin_linux
LOG="$ROOT/work/build_linux.log"
mkdir -p work
: > "$LOG"

# build_if NAME SRC [SRC...]  (first existing source is used)
build_if() {
  name="$1"; shift
  for src in "$@"; do
    if [ -f "$src" ]; then
      echo "=== $name  <- $src" | tee -a "$LOG"
      g++ -O3 -std=c++17 -pthread -o "bin_linux/$name" "$src" 2>&1 | head -8 | tee -a "$LOG"
      return
    fi
  done
  echo "skip $name (source not found)" | tee -a "$LOG"
}

# --- slow-cooling engine (gcg.cpp, Apache-2.0, fleongg) ---
SLOW_DIR=""
[ -f vendor/slow_cooling/gcg.cpp ] && SLOW_DIR="vendor/slow_cooling"
[ -f public/santa-2026-slow-cooling-engine-and-programs/engine/gcg.cpp ] && SLOW_DIR="public/santa-2026-slow-cooling-engine-and-programs/engine"
if [ -n "$SLOW_DIR" ]; then
  echo "=== anneal (slow-cooling)  <- $SLOW_DIR" | tee -a "$LOG"
  ( cd "$SLOW_DIR" && g++ -O3 -march=x86-64-v3 -std=c++20 -pthread gcg.cpp -o "$ROOT/bin_linux/anneal" 2>&1 | head -8 | tee -a "$LOG" )
else
  echo "skip anneal (slow_cooling source not found)" | tee -a "$LOG"
fi

# --- vendored engines ---
build_if lns       vendor/lns/lns.cpp public/method_outputs/engine_race_lns_cpp.cpp
build_if triwalk   vendor/triwalk/triwalk.cpp public/santa-2026-dag-lns-programs/triwalk.cpp
build_if hyperwalk vendor/hyperwalk/hyperwalk.cpp public/santa-2026-hyperwalk-programs-127988/hyperwalk.cpp
build_if rb_wrs    vendor/hyperwalk/rb_wrs.cpp public/santa-2026-hyperwalk-programs-127988/rb_wrs.cpp

# --- optional engines only available after downloading public datasets ---
build_if mega_lns         public/santa-2026-hyperwalk-programs-127988/mega_lns.cpp
build_if co_beam          public/santa-2026-hyperwalk-programs-127988/co_beam.cpp
build_if elf_lns          public/santa-2026-solver/elf_lns.cpp
build_if elf_helper_elim  public/santa-2026-solver/elf_helper_elim.cpp
build_if elf_solver       public/santa-2026-solver/elf_solver.cpp
build_if elfopt           public/santa-2026-dag-lns-programs/elfopt.cpp
build_if exact            public/method_outputs/kirilltym__124-518-find-a-shortcut-from-scratch-on-cpu/exact.cpp

ls -la bin_linux
