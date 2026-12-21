import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import os, subprocess, sys, glob, time

ROOT = ROOT
BIN = os.path.join(ROOT, "bin")
os.makedirs(BIN, exist_ok=True)
srcs = {
    "hyperwalk": r"public\santa-2026-hyperwalk-programs-127988\hyperwalk.cpp",
    "triwalk": r"public\santa-2026-dag-lns-programs\triwalk.cpp",
    "rb_wrs": r"public\santa-2026-hyperwalk-programs-127988\rb_wrs.cpp",
    "mega_lns": r"public\santa-2026-hyperwalk-programs-127988\mega_lns.cpp",
    "co_beam": r"public\santa-2026-hyperwalk-programs-127988\co_beam.cpp",
    "elf_lns": r"public\santa-2026-solver\elf_lns.cpp",
    "elf_helper_elim": r"public\santa-2026-solver\elf_helper_elim.cpp",
    "elf_solver": r"public\santa-2026-solver\elf_solver.cpp",
    "elfopt": r"public\santa-2026-dag-lns-programs\elfopt.cpp",
}
only = sys.argv[1:] or list(srcs)
for name in only:
    src = os.path.join(ROOT, srcs[name])
    out = os.path.join(BIN, name + ".exe")
    t0 = time.time()
    cmd = ["g++", "-O2", "-std=c++17", "-o", out, src]
    p = subprocess.run(cmd, capture_output=True, text=True)
    print(f"== {name}: rc={p.returncode} ({time.time()-t0:.0f}s)")
    if p.returncode != 0:
        print((p.stderr or "")[:1500])
