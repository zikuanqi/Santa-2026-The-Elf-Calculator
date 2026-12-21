import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Run kirilltym's shortcut.py (six-step square shortcut search, Apache-2.0 notebook
output) over all puzzles with the current submission, validate and merge improvements.
"""
import argparse, csv, json, os, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

ROOT = ROOT
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from elfcore import simulate

ROOT_WSL = ("/mnt/" + ROOT[0].lower() + ROOT[2:].replace("\\", "/")) if (len(ROOT) > 2 and ROOT[1] == ":") else ROOT.replace("\\", "/")
WSL = ["wsl", "-d", os.environ.get("WSL_DISTRO", "Ubuntu-24.04"), "--"]
KDIR = ROOT_WSL + "/public/method_outputs/kirilltym__124-518-find-a-shortcut-from-scratch-on-cpu"
SUBDIR = ROOT_WSL + "/work/shortcut_out"


def load_puzzles():
    P = {}
    with open(os.path.join(ROOT, "data", "puzzles.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            P[r["id"]] = (json.loads(r["starting_values"]), json.loads(r["targets"]),
                          int(r["value_limit"]), int(r["registers"]))
    return P


def load_sub(path):
    with open(path, encoding="utf-8") as f:
        return {r["id"]: json.loads(r["program"]) for r in csv.DictReader(f)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--secs", type=int, default=120)
    ap.add_argument("--inp", default="submission_merge.csv")
    ap.add_argument("--ids", default="")
    ap.add_argument("--out", default="work/best_shortcut.csv")
    a = ap.parse_args()
    P = load_puzzles()
    S = load_sub(os.path.join(ROOT, a.inp))
    ids = sorted(P)
    if a.ids:
        sel = {l.strip() for l in open(os.path.join(ROOT, a.ids)) if l.strip()}
        ids = [i for i in ids if i in sel]
    outdir = os.path.join(ROOT, "work", "shortcut_out")
    os.makedirs(outdir, exist_ok=True)
    best = dict(S)
    lock = threading.Lock()
    hits = 0
    done = 0
    t0 = time.time()

    def run(pid):
        nonlocal hits
        outf = os.path.join(outdir, pid + ".csv")
        if os.path.exists(outf):
            os.remove(outf)
        cmds = (f"cd '{KDIR}' && timeout {a.secs} python3 shortcut.py {ROOT_WSL}/data/puzzles.csv "
                f"{ROOT_WSL}/{a.inp.replace(chr(92), '/')} {pid} "
                f"--solver {ROOT_WSL}/bin_linux/exact -o {SUBDIR}/{pid}.csv")
        try:
            p = subprocess.run(WSL + ["bash", "-c", cmds], capture_output=True, text=True,
                               timeout=a.secs + 60)
        except Exception:
            return
        if os.path.exists(outf):
            try:
                with open(outf, encoding="utf-8") as f:
                    for r in csv.DictReader(f):
                        if r["id"] == pid:
                            prog = json.loads(r["program"])
                            starts, targets, L, NR = P[pid]
                            ok, msg, regs, produced, n = simulate(starts, L, prog, NR, targets)
                            with lock:
                                if ok and n < len(best[pid]):
                                    best[pid] = prog
                                    hits += 1
                                    tmp = os.path.join(ROOT, a.out) + ".tmp"
                                    with open(tmp, "w", encoding="utf-8", newline="") as wf:
                                        w = csv.writer(wf)
                                        w.writerow(["id", "program"])
                                        for k in sorted(best):
                                            w.writerow([k, json.dumps(best[k], separators=(",", ":"))])
                                    os.replace(tmp, os.path.join(ROOT, a.out))
                                    print(f"IMPROVED {pid}: {len(S[pid])} -> {n}", flush=True)
            except Exception:
                pass

    import shutil
    shutil.copyfile(os.path.join(ROOT, a.inp), os.path.join(ROOT, a.out))
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for i, _ in enumerate(ex.map(run, ids)):
            done += 1
            if done % 50 == 0:
                print(f"{done}/{len(ids)} hits={hits} elapsed={time.time()-t0:.0f}s", flush=True)
    print("DONE hits", hits, "elapsed", round(time.time() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
