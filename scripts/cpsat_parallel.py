import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Parallel CP-SAT search driver: run cpsat_search2.solve on puzzle subsets in
worker processes, convert any shorter value set to a register program, validate,
and merge into a full submission CSV.
"""
import argparse, csv, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor

ROOT = ROOT
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from build_program import build, verify_build

_P = _S = None


def _init():
    global _P, _S
    if _P is None:
        from cpsat_search2 import load_all
        _P, _S = load_all()


def task(args):
    pid, secs, cworkers, procs, seed, K = args
    _init()
    from cpsat_search2 import solve
    starts, targets, L = _P[pid]
    prog = _S[pid]
    res = solve(pid, starts, targets, L, prog, secs, workers=cworkers, seed=seed, hard_bound=True, K=K)
    if res is None or "chosen" not in res:
        return pid, None, (None if res is None else res.get("status")), 0, 0, 0
    Vp = set(res["chosen"])
    b = build(starts, Vp | set(starts), targets, L, attempts=120, seed=seed)
    if b is None:
        return pid, None, "build_fail", res.get("C", 0), res.get("R", 0), res.get("elapsed", 0)
    prog2, peak = b
    ok = verify_build(starts, Vp | set(starts), targets, L, prog2)
    if not ok or len(prog2) >= len(prog):
        return pid, None, "not_better", res.get("C", 0), res.get("R", 0), res.get("elapsed", 0)
    return pid, prog2, "IMPROVED", res.get("C", 0), res.get("R", 0), res.get("elapsed", 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--secs", type=float, default=20)
    ap.add_argument("--cworkers", type=int, default=3)
    ap.add_argument("--procs", type=int, default=6)
    ap.add_argument("--K", type=int, default=250)
    ap.add_argument("--ids", default="")
    ap.add_argument("--out", default="work/cpsat_best.csv")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    with open(os.path.join(ROOT, "submission_merge.csv"), encoding="utf-8") as f:
        S = {r["id"]: json.loads(r["program"]) for r in csv.DictReader(f)}
    ids = sorted(S)
    if a.ids:
        sel = {l.strip() for l in open(os.path.join(ROOT, a.ids)) if l.strip()}
        ids = [i for i in ids if i in sel]
    out = os.path.join(ROOT, a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    import shutil
    shutil.copyfile(os.path.join(ROOT, "submission_merge.csv"), out)
    t0 = time.time()
    hits = 0
    args = [(pid, a.secs, a.cworkers, a.procs, a.seed + i, a.K) for i, pid in enumerate(ids)]
    done = 0
    with ProcessPoolExecutor(max_workers=a.procs) as ex:
        for pid, prog2, status, C, R, el in ex.map(task, args, chunksize=1):
            done += 1
            if prog2 is not None and status == "IMPROVED":
                S[pid] = prog2
                hits += 1
                tmp = out + ".tmp"
                with open(tmp, "w", encoding="utf-8", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["id", "program"])
                    for k in sorted(S):
                        w.writerow([k, json.dumps(S[k], separators=(",", ":"))])
                os.replace(tmp, out)
                with open(os.path.join(ROOT, "work", "cpsat_hits.csv"), "a", encoding="utf-8") as f:
                    f.write(f"{pid},{time.strftime('%Y-%m-%d %H:%M:%S')},{status}\n")
                print(f"IMPROVED {pid} -> {len(prog2)} (C={C} R={R} t={el:.1f}s)", flush=True)
            if done % 10 == 0:
                print(f"{done}/{len(ids)} hits={hits} elapsed={time.time()-t0:.0f}s", flush=True)
    print("DONE hits", hits, "elapsed", round(time.time() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
