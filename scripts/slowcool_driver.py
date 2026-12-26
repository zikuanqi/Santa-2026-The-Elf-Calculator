import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Run the fleongg slow-cooling engine (Apache-2.0) over puzzles, validate and merge.

The engine takes jobs of the form:
  J <puzzle id> <seconds> <seed> <n>
  <op> <i> <j> <d>   (n lines)
and writes R blocks with the resulting programs.

Starts can be the current frontier programs and/or the constructor programs from
the dataset's starts.csv.
"""
import argparse, csv, json, os, random, subprocess, sys, time

ROOT = ROOT
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from elfcore import simulate, write_submission_csv

ROOT_WSL = ("/mnt/" + ROOT[0].lower() + ROOT[2:].replace("\\", "/")) if (len(ROOT) > 2 and ROOT[1] == ":") else ROOT.replace("\\", "/")
WSL = ["wsl", "-d", os.environ.get("WSL_DISTRO", "Ubuntu-24.04"), "--"]
if os.path.exists(os.path.join(ROOT, "public", "santa-2026-slow-cooling-engine-and-programs", "engine", "anneal.cfg")):
    ENG_REL = "/public/santa-2026-slow-cooling-engine-and-programs/engine"
else:
    ENG_REL = "/vendor/slow_cooling"
BIN = ROOT_WSL + "/bin_linux/anneal"
ENG = ROOT_WSL + ENG_REL
PUZ = ROOT_WSL + "/data/puzzles.csv"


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
    with open(path, encoding="utf-8") as f:
        return {r["id"]: json.loads(r["program"]) for r in csv.DictReader(f)}


def load_starts():
    paths = [os.path.join(ROOT, "public", "santa-2026-slow-cooling-engine-and-programs", "starts.csv"),
             os.path.join(ROOT, "vendor", "slow_cooling", "starts.csv")]
    path = next((p for p in paths if os.path.exists(p)), None)
    if path is None:
        return {}
    out = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out.setdefault(r["id"], []).append(json.loads(r["program"]))
    return out


def load_bank():
    paths = [
        os.path.join(ROOT, "public", "santa-2026-two-program-lineages", "bank.csv"),
        os.path.join(ROOT, "public", "santa-2026-frontier-lineage-bank", "bank.csv"),
    ]
    out = {}
    seen = set()
    for path in paths:
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                try:
                    prog = json.loads(r["program"])
                except Exception:
                    continue
                key = (r["id"], len(prog), json.dumps(prog, separators=(",", ":")))
                if key in seen:
                    continue
                seen.add(key)
                out.setdefault(r["id"], []).append(prog)
    return out


def parse_out(path):
    """Yield (pid, start_len, new_len, program)."""
    if not os.path.exists(path):
        return
    cur = None
    pid = None
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            w = line.split()
            if not w:
                continue
            if w[0] == "R":
                if cur is not None:
                    yield pid, slen, nlen, cur
                pid = w[1]
                slen = int(w[2]) if len(w) > 2 else 0
                nlen = int(w[3]) if len(w) > 3 else 0
                cur = []
            elif cur is not None:
                if len(w) >= 4 and w[0] in ("+", "-", "*", "/"):
                    cur.append([w[0], int(w[1]), int(w[2]), int(w[3])])
    if cur is not None:
        yield pid, slen, nlen, cur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--secs", type=float, default=120)
    ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--ids", default="")
    ap.add_argument("--start", default="frontier",
                    choices=["frontier", "starts", "bank", "both", "all"])
    ap.add_argument("--threads", type=int, default=18)
    ap.add_argument("--cfg", default="anneal.cfg")
    ap.add_argument("--rb", default="0.5")
    ap.add_argument("--inp", default="submission_merge.csv")
    ap.add_argument("--out", default="work/best_slowcool.csv")
    ap.add_argument("--maxjobs", type=int, default=0)
    ap.add_argument("--seed-base", type=int, default=1000)
    ap.add_argument("--timeout-extra", type=int, default=900)
    a = ap.parse_args()

    P = load_puzzles()
    best_path = os.path.join(ROOT, a.out)
    if not os.path.exists(best_path):
        import shutil
        shutil.copyfile(os.path.join(ROOT, a.inp), best_path)
    S = load_sub(best_path)
    # fold in the latest public merge so "frontier" starts are never stale
    cur_path = os.path.join(ROOT, a.inp)
    if os.path.exists(cur_path):
        cur = load_sub(cur_path)
        changed = False
        for k, p in cur.items():
            if k not in S or len(p) < len(S[k]):
                S[k] = p
                changed = True
        if changed:
            write_submission_csv(best_path, S, sorted(S))
    starts = load_starts()
    bank = load_bank() if a.start in ("bank", "both", "all") else {}
    ids = sorted(P)
    if a.ids:
        sel = {l.strip() for l in open(os.path.join(ROOT, a.ids)) if l.strip()}
        ids = [i for i in ids if i in sel]

    jobs = []
    rng = random.Random(a.seed_base)
    for pid in ids:
        srcs = []
        if a.start in ("frontier", "all"):
            srcs.append(("frontier", S[pid]))
        if a.start in ("starts", "both", "all"):
            if pid in starts:
                srcs.append(("starts", starts[pid]))
        if a.start in ("bank", "both", "all"):
            if pid in bank:
                cur_len = len(S[pid])
                near = [p for p in bank[pid] if cur_len <= len(p) <= cur_len + 12]
                if near:
                    srcs.append(("bank", near))
        for name, prog in srcs:
            for k in range(a.seeds):
                if name in ("starts", "bank"):
                    p = rng.choice(prog)
                else:
                    p = prog
                jobs.append((pid, a.seed_base + k * 100003 + (hash(pid) % 100000), p, name))
    if a.maxjobs:
        jobs = jobs[: a.maxjobs]
    if not jobs:
        print("no jobs"); return

    jobfile = os.path.join(ROOT, "work", "slowcool_jobs.txt")
    outfile = os.path.join(ROOT, "work", "slowcool_out.txt")
    if os.path.exists(outfile):
        os.remove(outfile)
    with open(jobfile, "w", encoding="utf-8", newline="\n") as f:
        for pid, seed, prog, name in jobs:
            f.write(f"J {pid} {int(a.secs)} {seed} {len(prog)}\n")
            for op, i, j, d in prog:
                f.write(f"{op} {i} {j} {d}\n")
    cmd = WSL + [BIN, "--puzzles", PUZ, "--best", ROOT_WSL + "/submission_merge.csv",
                 "--jobs", ROOT_WSL + "/work/slowcool_jobs.txt",
                 "--threads", str(a.threads), "--secs", str(a.secs), "--cyc", str(a.secs),
                 "--rb", a.rb, "--cfg", f"{ENG}/{a.cfg}",
                 "--out", ROOT_WSL + "/work/slowcool_out.txt"]
    t0 = time.time()
    timeout = int(len(jobs) * a.secs / max(1, a.threads) * 1.5 + a.timeout_extra)
    print(f"running {len(jobs)} jobs; secs/job={a.secs} threads={a.threads} timeout={timeout}s", flush=True)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        out, err = proc.communicate(timeout=timeout)
        print("rc", proc.returncode, "elapsed", round(time.time() - t0), "s", flush=True)
        if out:
            print("stdout tail:", out[-500:], flush=True)
        if err and proc.returncode != 0:
            print("stderr tail:", err[-500:], flush=True)
    except subprocess.TimeoutExpired:
        print("TIMEOUT after", round(time.time() - t0), "s; killing engine and parsing partial output", flush=True)
        try:
            subprocess.run(WSL + ["pkill", "-f", "bin_linux/anneal"], capture_output=True, timeout=30)
        except Exception:
            pass
        try:
            proc.kill()
        except Exception:
            pass
        try:
            proc.communicate(timeout=15)
        except Exception:
            pass

    imp = 0
    gain = 0
    seen = set()
    for pid, slen, nlen, prog in parse_out(outfile):
        if pid not in P or pid in seen:
            continue
        seen.add(pid)
        ok, msg, regs, produced, n = simulate(P[pid]["starts"], P[pid]["limit"], prog,
                                             P[pid]["registers"], P[pid]["targets"])
        if not ok:
            continue
        if n < len(S[pid]):
            before = len(S[pid])
            gain += before - n
            S[pid] = prog
            imp += 1
            print(f"IMPROVED {pid}: {before} -> {n}", flush=True)
    print(f"done: improved={imp} gain={gain} total={sum(len(p) for p in S.values())}", flush=True)
    write_submission_csv(best_path, S, sorted(P))
    # fold into the public own_work tree and submit if strictly better
    own = os.path.join(ROOT, "public", "own_work")
    os.makedirs(own, exist_ok=True)
    import shutil
    shutil.copyfile(best_path, os.path.join(own, "best_slowcool.csv"))
    if imp > 0:
        subprocess.run([sys.executable, "-X", "utf8", os.path.join(ROOT, "scripts", "merge_public.py")],
                       capture_output=True, text=True, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        subprocess.run([sys.executable, "-X", "utf8", os.path.join(ROOT, "scripts", "finalize.py"), "--submit",
                        "--message", f"Slow-cooling run {time.strftime('%Y-%m-%d %H:%M')}: gain {gain}"],
                       capture_output=True, text=True, env=dict(os.environ, PYTHONIOENCODING="utf-8"))


if __name__ == "__main__":
    main()
