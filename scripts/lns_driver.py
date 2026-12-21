import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Run the value-set LNS engine (Victor Barbarich lns.cpp v3, Apache-2.0) over puzzles.

Input format:  id nStart starts... nTargets targets... limit nVals vals...
Output format: id len (value op i j)*len      operands indexed into starts+values
"""
import argparse, csv, json, os, subprocess, sys, threading, time, random
from concurrent.futures import ThreadPoolExecutor

ROOT = ROOT
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from elfcore import simulate, write_submission_csv

ROOT_WSL = ("/mnt/" + ROOT[0].lower() + ROOT[2:].replace("\\", "/")) if (len(ROOT) > 2 and ROOT[1] == ":") else ROOT.replace("\\", "/")
WSL = ["wsl", "-d", os.environ.get("WSL_DISTRO", "Ubuntu-24.04"), "--"]
BIN = ROOT_WSL + "/bin_linux"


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


def value_rows(p, prog):
    reg = [None] * 48
    for i, v in enumerate(p["starts"]):
        reg[i] = v
    out = []
    for op, x, y, d in prog:
        a, b = reg[x], reg[y]
        z = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a // b
        out.append(z)
        reg[d] = z
    return out


def lns_line(p, prog):
    vals = value_rows(p, prog)
    return " ".join(map(str, [p["id"], len(p["starts"]), *p["starts"], len(p["targets"]),
                              *p["targets"], p["limit"], len(vals), *vals])) + "\n"


def lns_program(p, toks):
    S = p["starts"]
    ns = len(S)
    n = len(toks) // 4
    steps = [(int(toks[4 * i]), toks[4 * i + 1], int(toks[4 * i + 2]), int(toks[4 * i + 3]))
             for i in range(n)]
    last = {}
    for i, (v, op, x, y) in enumerate(steps):
        last[x] = last[y] = i
    reg = {i: i for i in range(ns)}
    free = list(range(47, ns - 1, -1))
    for i in range(ns):
        if i not in last:
            free.append(reg.pop(i))
    prog = []
    for i, (v, op, x, y) in enumerate(steps):
        rx, ry = reg[x], reg[y]
        for z in {x, y}:
            if last[z] == i:
                free.append(reg.pop(z))
        if not free:
            return None
        d = free.pop()
        prog.append([op, rx, ry, d])
        if last.get(ns + i, -1) > i:
            reg[ns + i] = d
        else:
            free.append(d)
    return prog


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--secs", type=float, default=10)
    ap.add_argument("--workers", type=int, default=18)
    ap.add_argument("--inp", default="submission_merge.csv")
    ap.add_argument("--out", default="work/best_lns.csv")
    ap.add_argument("--ids", default="")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--log", default="work/engine_lns.csv")
    a = ap.parse_args()

    P = load_puzzles()
    best_path = os.path.join(ROOT, a.out)
    os.makedirs(os.path.dirname(best_path), exist_ok=True)
    if not os.path.exists(best_path):
        import shutil
        shutil.copyfile(os.path.join(ROOT, a.inp), best_path)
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
        logw.writerow(["time", "engine", "id", "before", "after", "secs", "seed"])
    stats = {"runs": 0, "improved": 0, "gain": 0, "errors": 0, "over": 0}
    t0 = time.time()

    def work(job):
        pid, rep = job
        with lock:
            cur = S.get(pid)
        if cur is None:
            return
        seed = a.seed + rep * 100003 + hash(pid) % 100000
        cmd = WSL + [f"{BIN}/lns", str(a.secs), str(seed)]
        try:
            p = subprocess.run(cmd, input=lns_line(P[pid], cur), capture_output=True, text=True,
                               timeout=a.secs * 3 + 90)
        except Exception:
            with lock:
                stats["errors"] += 1
            return
        if p.returncode != 0:
            with lock:
                stats["errors"] += 1
            return
        out = None
        for line in p.stdout.splitlines():
            tok = line.split()
            if tok and tok[0] == pid:
                prog = lns_program(P[pid], tok[2:])
                if prog is not None:
                    out = prog
        with lock:
            stats["runs"] += 1
            if out is None:
                return
            ok, msg, regs, produced, n = simulate(P[pid]["starts"], P[pid]["limit"], out,
                                                 P[pid]["registers"], P[pid]["targets"])
            if not ok:
                return
            before = len(S[pid])
            if n < before:
                S[pid] = out
                stats["improved"] += 1
                stats["gain"] += before - n
                logw.writerow([int(time.time()), "lns", pid, before, n, a.secs, seed])
                logf.flush()
                tmp = best_path + ".tmp"
                write_submission_csv(tmp, S, sorted(P))
                os.replace(tmp, best_path)
                print(f"IMPROVED {pid}: {before} -> {n} (gain {stats['gain']})", flush=True)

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
