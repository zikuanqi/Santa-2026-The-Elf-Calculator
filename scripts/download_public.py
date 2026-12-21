import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import subprocess, sys, os, json, time

OUT = os.path.join(ROOT, 'public')
os.makedirs(OUT, exist_ok=True)

refs = sys.argv[1:] if len(sys.argv) > 1 else [
    "ishankarnick/santa-2026-frontier-programs",
    "alexchilton/santa-2026-rudolph-programs",
    "boruikang/santa-2026-leaderboard-and-baseline-intel",
    "georgymamarin/santa-2026-two-program-lineages",
    "ozertuu/santa-2026-sota-portfolio-programs",
    "evgendvorkin/santa-2026-arithmetic-program-atlas",
    "sefacicek46/santa-2026-hyperwalk-programs-127988",
    "zhurunda/santa-2026-verified-frontier-programs",
    "raunakdey07/santa-2026-solver",
]

for ref in refs:
    name = ref.split("/")[-1]
    dest = os.path.join(OUT, name)
    os.makedirs(dest, exist_ok=True)
    t0 = time.time()
    p = subprocess.run(["kaggle", "datasets", "download", "-d", ref, "-p", dest, "--unzip", "--force"],
                       capture_output=True, text=True)
    print(f"=== {name}: rc={p.returncode} ({time.time()-t0:.1f}s)")
    print((p.stdout or "").strip()[-500:])
    if p.returncode != 0:
        print("ERR:", (p.stderr or "").strip()[-500:])
    for root, dirs, files in os.walk(dest):
        for f in files:
            fp = os.path.join(root, f)
            print(f"   {os.path.relpath(fp, dest)}  {os.path.getsize(fp)/1e6:.2f}MB")
