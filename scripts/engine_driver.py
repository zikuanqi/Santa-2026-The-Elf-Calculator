import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Run compiled value-set engines over puzzles, validate, and merge improvements.

Usage:
  python engine_driver.py --engine hyperwalk --secs 8 --workers 16 \
      --in submission_merge.csv --out work/best.csv [--ids ids.txt] [--seed 1]
"""
import argparse, csv, json, os, subprocess, sys, threading, time, random, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = ROOT
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from elfcore import simulate, write_submission_csv

ROOT_WSL = ("/mnt/" + ROOT[0].lower() + ROOT[2:].replace("\\", "/")) if (len(ROOT) > 2 and ROOT[1] == ":") else ROOT.replace("\\", "/")
WSL = ["wsl", "-d", os.environ.get("WSL_DISTRO", "Ubuntu-24.04"), "--"]
BIN = ROOT_WSL + "/bin_linux"

CONFIGS = {
    "hyperwalk": [
        ["--cap", "2", "--T", "0.2", "--rb", "0.85", "--deep", "0.3"],
        ["--cap", "1", "--T", "0.25", "--rb", "0.6", "--deep", "0.1"],
        ["--cap", "3", "--T", "0.25", "--rb", "0.55", "--deep", "0.5"],
        ["--cap", "2", "--T", "0.2", "--rb", "0.85", "--deep", "0.4"],
        ["--cap", "3", "--T", "0.2", "--rb", "0.85", "--deep", "0.2"],
        ["--pu0", "0.035", "--pu1", "0.0001", "--cycles", "3", "--rb", "0.85", "--deep", "0.4"],
        ["--pu0", "0.06", "--pu1", "0.0002", "--cycles", "4", "--rb", "0.75", "--deep", "0.3"],
        ["--pu0", "0.02", "--pu1", "0.00005", "--cycles", "2", "--rb", "0.85", "--deep", "0.4"],
    ],
    "triwalk": [
        ["--cap", "1", "--T", "0.2", "--rb", "0.6", "--deep", "0.1"],
        ["--cap", "2", "--T", "0.2", "--rb", "0.85", "--deep", "0.4"],
        ["--rb", "0.85", "--deep", "0.4", "--pu0", "0.02", "--pu1", "0.0005"],
        ["--cap", "1", "--T", "0.2", "--rb", "0.85", "--deep", "0.4"],
        ["--cap", "3", "--T", "0.2", "--rb", "0.85", "--deep", "0.2"],
        ["--pu0", "0.035", "--pu1", "0.0001", "--cycles", "3", "--rb", "0.85", "--deep", "0.4"],
        ["--pu0", "0.06", "--pu1", "0.0002", "--cycles", "4", "--rb", "0.75", "--deep", "0.3"],
        ["--pu0", "0.02", "--pu1", "0.00005", "--cycles", "2", "--rb", "0.85", "--deep", "0.4"],
    ],
    "rb_wrs": [[]],
}


def load_puzzles():
    P = {}
    with open(os.path.join(ROOT, "data", "puzzles.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            P[r["id"]] = dict(
                id=r["id"], starts=json.loads(r["starting_values"]),
                targets=json.loads(r["targets"]), limit=int(r["value_limit"]),
                registers=int(r["registers"]))
    return P


def load_sub(path):
    S = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            S[r["id"]] = json.loads(r["program"])
    return S


def block(p, prog):
    parts = ["P", p["id"], str(len(p["starts"]))] + [str(x) for x in p["starts"]]
    parts += [str(len(p["targets"]))] + [str(x) for x in p["targets"]]
    parts += [str(p["limit"]), str(p["registers"]), str(len(prog))]
    return "\n".join([" ".join(parts)] + ["%s %d %d %d" % tuple(x) for x in prog]) + "\n"


def parse_results(text):
    res = {}
    lines = text.split("\n")
    k = 0
    while k < len(lines):
        ln = lines[k].split()
        if ln and ln[0] == "R":
            pid, n = ln[1], int(ln[3])
            prog = []
            for t in range(n):
                op, i, j, d = lines[k + 1 + t].split()
                prog.append([op, int(i), int(j), int(d)])
            res[pid] = prog
            k += n + 1
        else:
            k += 1
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="hyperwalk")
    ap.add_argument("--secs", type=float, default=8)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--inp", default="submission_merge.csv")
    ap.add_argument("--out", default="work/best.csv")
    ap.add_argument("--ids", default="")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--log", default="work/engine_log.csv")
    a = ap.parse_args()

    P = load_puzzles()
    best_path = os.path.join(ROOT, a.out)
    in_path = os.path.join(ROOT, a.inp)
    os.makedirs(os.path.dirname(best_path), exist_ok=True)
    if not os.path.exists(best_path):
        import shutil
        shutil.copyfile(in_path, best_path)
    S = load_sub(best_path)
    ids = sorted(P)
    if a.ids:
        sel = {l.strip() for l in open(os.path.join(ROOT, a.ids)) if l.strip()}
        ids = [i for i in ids if i in sel]

    lock = threading.Lock()
    log_path = os.path.join(ROOT, a.log)
    new_log = not os.path.exists(log_path)
    logf = open(log_path, "a", newline="", encoding="utf-8")
    logw = csv.writer(logf)
    if new_log:
        logw.writerow(["time", "engine", "id", "before", "after", "secs", "seed", "cfg"])
    stats = {"runs": 0, "improved": 0, "gain": 0, "errors": 0}
    t0 = time.time()

    def work(job):
        pid, rep = job
        with lock:
            cur = S.get(pid)
        if cur is None:
            return
        cfg = random.choice(CONFIGS[a.engine])
        seed = a.seed + rep * 100003 + hash(pid) % 100000
        cmd = WSL + [f"{BIN}/{a.engine}", "--time", str(a.secs), "--seed", str(seed)] + cfg
        try:
            p = subprocess.run(cmd, input=block(P[pid], cur), capture_output=True, text=True,
                               timeout=a.secs * 4 + 90)
        except Exception:
            with lock:
                stats["errors"] += 1
            return
        if p.returncode != 0:
            with lock:
                stats["errors"] += 1
            return
        res = parse_results(p.stdout).get(pid)
        with lock:
            stats["runs"] += 1
            if res is None:
                return
            ok, msg, regs, produced, n = simulate(P[pid]["starts"], P[pid]["limit"], res,
                                                 P[pid]["registers"], P[pid]["targets"])
            if not ok:
                return
            before = len(S[pid])
            if n < before:
                S[pid] = res
                stats["improved"] += 1
                stats["gain"] += before - n
                logw.writerow([int(time.time()), a.engine, pid, before, n, a.secs, seed, " ".join(cfg)])
                logf.flush()
                tmp = best_path + ".tmp"
                write_submission_csv(tmp, S, sorted(P))
                os.replace(tmp, best_path)
                print(f"IMPROVED {pid}: {before} -> {n} (total gain {stats['gain']})", flush=True)

    jobs = [(pid, rep) for rep in range(a.repeats) for pid in ids]
    random.shuffle(jobs)
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(work, j) for j in jobs]
        for i, fut in enumerate(futs):
            fut.result()
            if (i + 1) % 50 == 0:
                with lock:
                    print(f"{i+1}/{len(jobs)} runs={stats['runs']} improved={stats['improved']} "
                          f"gain={stats['gain']} err={stats['errors']} elapsed={time.time()-t0:.0f}s", flush=True)
    print("DONE", stats, "elapsed", round(time.time() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
