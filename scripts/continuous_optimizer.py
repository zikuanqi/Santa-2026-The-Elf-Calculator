import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Unattended continuous optimizer.

Cycle (every `interval` seconds):
  1. discover/download updated public datasets + notebook outputs, rebuild the validated
     merge, submit if strictly better than submissions.json;
  2. run targeted searches (shortcut.py scan + short LNS) on puzzles that just changed;
  3. for the rest of the cycle window, rotate engines (lns / triwalk / hyperwalk) over
     puzzle shards, merging/submitting any validated improvement.

Logs to work/continuous.log; state in submissions.json, work/own_best.csv,
work/prev_submission.csv, public/own_work/*.csv.
"""
import argparse, csv, json, os, random, re, shutil, subprocess, sys, time

ROOT = ROOT
PY = sys.executable
LOG = os.path.join(ROOT, "work", "continuous.log")
STATE = os.path.join(ROOT, "submissions.json")
KEY_DATASETS = [
    "ishankarnick/santa-2026-frontier-programs",
    "alexchilton/santa-2026-rudolph-programs",
    "leoprovorov/santa-2026-ice-and-fire-programs",
    "georgymamarin/santa-2026-two-program-lineages",
    "ozertuu/santa-2026-sota-portfolio-programs",
    "goodpjw2008/santa-2026-dag-lns-programs",
    "sefacicek46/santa-2026-hyperwalk-programs-127988",
    "viktorbarbarich/santa-2026-value-graph-lns-programs",
]
ENGINES = ["lns", "triwalk", "hyperwalk"]


def log(msg):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def state():
    if os.path.exists(STATE):
        try:
            return json.load(open(STATE, encoding="utf-8-sig"))
        except Exception:
            pass
    return {"score": 10**18}


def run(cmd, timeout, env):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
        return p.returncode, (p.stdout or ""), (p.stderr or "")
    except Exception as e:
        return -1, "", str(e)


def load_programs(path):
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                out[r["id"]] = json.loads(r["program"])
            except Exception:
                pass
    return out


def total_of(progs):
    return sum(len(p) for p in progs.values())


def write_programs(path, progs):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "program"])
        for k in sorted(progs):
            w.writerow([k, json.dumps(progs[k], separators=(",", ":"))])


def write_min_merge(a, b, out):
    prog = load_programs(a)
    for k, p in load_programs(b).items():
        if k not in prog or len(p) < len(prog[k]):
            prog[k] = p
    write_programs(out, prog)


def merge_and_submit(env, tag):
    rc, out, err = run([PY, "-X", "utf8", os.path.join(ROOT, "scripts", "merge_public.py")], 900, env)
    m = re.search(r"MERGED TOTAL: (\d+)", out or "")
    total = int(m.group(1)) if m else None
    ok = (total is not None) and ("bad: 0" in (out or ""))
    log(f"[{tag}] merge total={total} valid={ok}")
    if not ok:
        return total
    st = state()
    if total < st.get("score", 10**18):
        shutil.copyfile(os.path.join(ROOT, "submission_merge.csv"), os.path.join(ROOT, "submission.csv"))
        msg = f"Continuous optimizer {tag}: {total} (verified merge)"
        rc, sout, serr = run([PY, "-u", "-X", "utf8", os.path.join(ROOT, "scripts", "submit_alt.py"),
                              os.path.join(ROOT, "submission.csv"), msg], 600, env)
        mm = re.search(r'"ref": (\d+)', sout or "")
        if mm:
            json.dump({"score": total, "ref": int(mm.group(1)),
                       "time": time.strftime("%Y-%m-%d %H:%M:%S"), "message": msg},
                      open(STATE, "w", encoding="utf-8"), indent=1)
            log(f"[{tag}] SUBMITTED ref={mm.group(1)} score={total}")
        else:
            log(f"[{tag}] submit failed: {(sout or '')[-200:]} {(serr or '')[-200:]}")
    return total


def refresh(env, tag):
    rc_d, out_d, err_d = run([PY, "-u", "-X", "utf8", os.path.join(ROOT, "scripts", "discover_datasets.py")],
                             2400, env)
    tail = (out_d or "").strip().splitlines()[-1:] if out_d else []
    log(f"[{tag}] discover rc={rc_d} tail={tail}")
    if rc_d != 0:
        run([PY, "-X", "utf8", os.path.join(ROOT, "scripts", "download_public.py")] + KEY_DATASETS, 1200, env)
    run([PY, "-X", "utf8", os.path.join(ROOT, "scripts", "pull_kernels.py")], 900, env)
    return merge_and_submit(env, tag)


def detect_changed():
    """Programs in submission_merge that differ from the previous snapshot; update snapshot."""
    prev_path = os.path.join(ROOT, "work", "prev_submission.csv")
    cur = load_programs(os.path.join(ROOT, "submission_merge.csv"))
    prev = load_programs(prev_path)
    changed = []
    if prev:
        changed = sorted(k for k, p in cur.items() if prev.get(k) != p)
    write_programs(prev_path, cur)
    if changed:
        open(os.path.join(ROOT, "work", "changed_ids.txt"), "w").write("\n".join(changed) + "\n")
    return changed


def own_improvement(env, path, tag):
    """Fold a full improved submission produced by our own tool into the public merge."""
    d = os.path.join(ROOT, "public", "own_work")
    os.makedirs(d, exist_ok=True)
    name = os.path.basename(path)
    shutil.copyfile(path, os.path.join(d, name))
    merge_and_submit(env, tag)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=12)
    ap.add_argument("--interval", type=int, default=900)
    ap.add_argument("--search-secs", type=float, default=15)
    ap.add_argument("--workers", type=int, default=18)
    ap.add_argument("--shards", type=int, default=8)
    a = ap.parse_args()
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    t0 = time.time()
    cycle = 0
    search_round = 0
    log(f"optimizer start hours={a.hours} interval={a.interval} search_secs={a.search_secs}")

    own = os.path.join(ROOT, "work", "own_best.csv")
    os.makedirs(os.path.dirname(own), exist_ok=True)
    if not os.path.exists(own):
        shutil.copyfile(os.path.join(ROOT, "submission_merge.csv"), own)
    # initialise previous-snapshot so the first cycle does not treat everything as changed
    prev_path = os.path.join(ROOT, "work", "prev_submission.csv")
    if not os.path.exists(prev_path):
        write_programs(prev_path, load_programs(os.path.join(ROOT, "submission_merge.csv")))

    with open(os.path.join(ROOT, "data", "puzzles.csv"), encoding="utf-8") as f:
        ids = sorted(r["id"] for r in csv.DictReader(f))

    while time.time() - t0 < a.hours * 3600:
        cycle += 1
        c0 = time.time()
        log(f"cycle {cycle} start")
        try:
            refresh(env, f"refresh{cycle}")
        except Exception as e:
            log(f"refresh error {e}")
        # targeted searches on puzzles that just changed
        try:
            changed = detect_changed()
            if changed:
                log(f"changed puzzles: {changed[:20]}{'...' if len(changed) > 20 else ''} (n={len(changed)})")
                ch_file = os.path.join(ROOT, "work", "changed_ids.txt")
                # square-shortcut scan
                out1 = os.path.join(ROOT, "work", "best_shortcut.csv")
                run([PY, "-u", "-X", "utf8", os.path.join(ROOT, "scripts", "shortcut_scan.py"),
                     "--workers", "6", "--secs", "60", "--inp", "submission_merge.csv",
                     "--ids", ch_file, "--out", out1], 300 + 60 * len(changed), env)
                if os.path.exists(out1) and total_of(load_programs(out1)) < total_of(load_programs(os.path.join(ROOT, "submission_merge.csv"))):
                    own_improvement(env, out1, f"shortcut{cycle}")
                # focused LNS on changed puzzles
                out2 = os.path.join(ROOT, "work", "best_changed_lns.csv")
                run([PY, "-u", "-X", "utf8", os.path.join(ROOT, "scripts", "lns_driver.py"),
                     "--secs", "30", "--workers", "8", "--inp", "submission_merge.csv",
                     "--ids", ch_file, "--out", out2, "--seed", str(random.randrange(1, 10**9)),
                     "--log", "work/engine_lns.csv"], 300 + 60 * len(changed), env)
                if os.path.exists(out2) and total_of(load_programs(out2)) < total_of(load_programs(os.path.join(ROOT, "submission_merge.csv"))):
                    own_improvement(env, out2, f"changedlns{cycle}")
        except Exception as e:
            log(f"targeted search error {e}")
        # continuously rotate engine searches until the next refresh window
        deadline = c0 + a.interval - 20
        while time.time() < deadline and time.time() - t0 < a.hours * 3600:
            try:
                engine = ENGINES[search_round % len(ENGINES)]
                shard_idx = search_round % a.shards
                shard = ids[shard_idx::a.shards]
                write_min_merge(os.path.join(ROOT, "submission_merge.csv"), own, own)
                shard_file = os.path.join(ROOT, "work", "own_shard.txt")
                open(shard_file, "w").write("\n".join(shard) + "\n")
                seed = random.randrange(1, 10**9)
                if engine == "lns":
                    cmd = [PY, "-u", "-X", "utf8", os.path.join(ROOT, "scripts", "lns_driver.py"),
                           "--secs", str(a.search_secs), "--workers", str(a.workers),
                           "--inp", os.path.join(ROOT, "submission_merge.csv"), "--out", own,
                           "--ids", shard_file, "--seed", str(seed), "--log", "work/engine_lns.csv"]
                else:
                    cmd = [PY, "-u", "-X", "utf8", os.path.join(ROOT, "scripts", "engine_driver.py"),
                           "--engine", engine, "--secs", str(a.search_secs), "--workers", str(a.workers),
                           "--inp", os.path.join(ROOT, "submission_merge.csv"), "--out", own,
                           "--ids", shard_file, "--seed", str(seed),
                           "--log", f"work/engine_{engine}.csv"]
                before = total_of(load_programs(own))
                rc, sout, serr = run(cmd, int(len(shard) * a.search_secs * 2 + 900), env)
                after = total_of(load_programs(own))
                gain = before - after
                log(f"search round={search_round} engine={engine} shard={shard_idx} n={len(shard)} "
                    f"rc={rc} gain={gain} cycle_elapsed={time.time()-c0:.0f}s")
                if gain > 0:
                    own_improvement(env, own, f"engine{cycle}_{search_round}")
            except Exception as e:
                log(f"search error {e}")
            search_round += 1
    log("optimizer done")


if __name__ == "__main__":
    main()
