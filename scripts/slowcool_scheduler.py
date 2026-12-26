import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Persistent slow-cooling scheduler.

Runs consecutive batches of slow-cooling jobs (alternating between the fleongg
constructor starts and current frontier programs), waiting whenever another
anneal process is already running. Each batch is executed through
slowcool_driver.py, which validates and auto-submits improvements.

Usage: python slowcool_scheduler.py --hours 72 --secs 5400 --batch 18 --threads 18
"""
import argparse, csv, json, os, random, subprocess, sys, time
from collections import Counter

ROOT = ROOT
PY = sys.executable
LOG = os.path.join(ROOT, "work", "slowcool_scheduler.log")
STATE = os.path.join(ROOT, "work", "slowcool_sched_state.json")
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")


def log(msg):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def anneal_running():
    try:
        p = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "pgrep", "-f", "bin_linux/anneal"],
                           capture_output=True, text=True, timeout=30)
        return p.returncode == 0
    except Exception:
        return False


def load_lengths():
    try:
        with open(os.path.join(ROOT, "submission_merge.csv"), encoding="utf-8") as f:
            return {r["id"]: len(json.loads(r["program"])) for r in csv.DictReader(f)}
    except Exception:
        return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=72)
    ap.add_argument("--secs", type=float, default=5400)
    ap.add_argument("--batch", type=int, default=18)
    ap.add_argument("--threads", type=int, default=18)
    ap.add_argument("--cfg", default="anneal.cfg")
    ap.add_argument("--frontier-every", type=int, default=3,
                    help="run a frontier-source round every N+1 rounds (0 = never)")
    ap.add_argument("--cycle", default="frontier,bank,frontier,starts",
                    help="comma-separated source cycle (frontier/bank/starts)")
    a = ap.parse_args()
    starts_ids = []
    sp = os.path.join(ROOT, "public", "santa-2026-slow-cooling-engine-and-programs", "starts.csv")
    if not os.path.exists(sp):
        sp = os.path.join(ROOT, "vendor", "slow_cooling", "starts.csv")
    if os.path.exists(sp):
        with open(sp, encoding="utf-8") as f:
            starts_ids = sorted(set(r["id"] for r in csv.DictReader(f)))
    bank_ids = []
    for bp in [os.path.join(ROOT, "public", "santa-2026-two-program-lineages", "bank.csv"),
               os.path.join(ROOT, "public", "santa-2026-frontier-lineage-bank", "bank.csv")]:
        if os.path.exists(bp):
            with open(bp, encoding="utf-8") as f:
                bank_ids += [r["id"] for r in csv.DictReader(f)]
    bank_ids = sorted(set(bank_ids))
    all_ids = sorted(load_lengths())
    state = {"attempts": {}, "round": 0}
    if os.path.exists(STATE):
        try:
            state = json.load(open(STATE, encoding="utf-8"))
        except Exception:
            pass
    attempts = Counter(state.get("attempts", {}))
    # mark puzzles already processed by earlier campaigns
    for fn in ("ids_sc_starts30.txt", "ids_sc_frontier30.txt", "ids_sc_long24.txt"):
        p = os.path.join(ROOT, "work", fn)
        if os.path.exists(p):
            for l in open(p):
                if l.strip():
                    attempts[l.strip()] += 1
    rnd = int(state.get("round", 0))
    t0 = time.time()
    log(f"scheduler start hours={a.hours} secs={a.secs} batch={a.batch} threads={a.threads}")

    while time.time() - t0 < a.hours * 3600:
        if anneal_running():
            time.sleep(60)
            continue
        rnd += 1
        cycle = [s.strip() for s in a.cycle.split(",") if s.strip()]
        source = cycle[(rnd - 1) % len(cycle)]
        if source == "frontier" and not a.frontier_every:
            source = "starts"
        pool = {"starts": starts_ids, "bank": bank_ids, "frontier": all_ids}[source]
        if not pool:
            time.sleep(60)
            continue
        lengths = load_lengths()
        random.shuffle(pool)
        if source == "starts":
            pool.sort(key=lambda p: attempts.get(p, 0))
        else:
            pool.sort(key=lambda p: (attempts.get(p, 0), -lengths.get(p, 0)))
        batch = pool[: a.batch]
        ids_file = os.path.join(ROOT, "work", "ids_sched_batch.txt")
        open(ids_file, "w").write("\n".join(batch) + "\n")
        for p in batch:
            attempts[p] += 1
        state = {"attempts": dict(attempts), "round": rnd}
        json.dump(state, open(STATE, "w", encoding="utf-8"), indent=1)
        log(f"round {rnd} source={source} n={len(batch)} secs={a.secs} ids={batch[:5]}...")
        cmd = [PY, "-u", "-X", "utf8", os.path.join(ROOT, "scripts", "slowcool_driver.py"),
               "--secs", str(a.secs), "--seeds", "1", "--ids", ids_file, "--start", source,
               "--threads", str(a.threads), "--cfg", a.cfg,
               "--inp", "submission_merge.csv", "--out", "work/best_slowcool.csv",
               "--seed-base", str(random.randrange(1, 10**9))]
        try:
            p = subprocess.run(cmd, timeout=int(len(batch) * a.secs / max(1, a.threads) * 1.6 + 1200), env=ENV)
            log(f"round {rnd} finished rc={p.returncode} elapsed={time.time()-t0:.0f}s")
        except Exception as e:
            log(f"round {rnd} error {e}")
            try:
                subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "pkill", "-f", "bin_linux/anneal"],
                               capture_output=True, timeout=30)
            except Exception:
                pass
        time.sleep(10)
    log("scheduler done")


if __name__ == "__main__":
    main()
