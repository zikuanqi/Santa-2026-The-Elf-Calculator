import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Refresh merge, validate, and optionally submit if the total improves.

Usage: python finalize.py [--submit] [--message "..."]
"""
import argparse, json, os, re, shutil, subprocess, sys, time, csv

ROOT = ROOT
STATE = os.path.join(ROOT, "submissions.json")
PY = sys.executable


def total_of(path):
    s = 0
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            s += len(json.loads(r["program"]))
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--submit", action="store_true")
    ap.add_argument("--message", default="refresh merge + own improvements")
    a = ap.parse_args()

    # fold our own search best into public tree so merge_public picks it up
    own = os.path.join(ROOT, "work", "best.csv")
    if os.path.exists(own):
        d = os.path.join(ROOT, "public", "own_work")
        os.makedirs(d, exist_ok=True)
        shutil.copyfile(own, os.path.join(d, "best.csv"))

    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([PY, "-X", "utf8", os.path.join(ROOT, "scripts", "merge_public.py")],
                       capture_output=True, text=True, env=env)
    m = re.search(r"MERGED TOTAL: (\d+)", p.stdout)
    print((p.stdout or "").strip().splitlines()[-4:] if p.stdout else p.stderr[-1000:])
    if not m:
        print("merge failed"); sys.exit(1)
    merged_total = int(m.group(1))

    v = subprocess.run([PY, "-X", "utf8", os.path.join(ROOT, "scripts", "validate_submission.py"),
                        os.path.join(ROOT, "submission_merge.csv")], capture_output=True, text=True, env=env)
    print(v.stdout.strip())
    if v.returncode != 0:
        print("validation failed"); sys.exit(1)

    state = {}
    if os.path.exists(STATE):
        try:
            state = json.load(open(STATE, encoding="utf-8-sig"))
        except Exception:
            state = {}
    best = state.get("score", 10**18)
    print("last submitted:", state.get("score"), "ref", state.get("ref"), "| merged:", merged_total)
    shutil.copyfile(os.path.join(ROOT, "submission_merge.csv"), os.path.join(ROOT, "submission.csv"))

    if a.submit and merged_total < best:
        r = subprocess.run([PY, "-u", "-X", "utf8", os.path.join(ROOT, "scripts", "submit_alt.py"),
                            os.path.join(ROOT, "submission.csv"), a.message],
                           capture_output=True, text=True, env=env, timeout=600)
        print(r.stdout[-500:], r.stderr[-300:])
        mm = re.search(r'"ref": (\d+)', r.stdout or "")
        if mm:
            state = {"score": merged_total, "ref": int(mm.group(1)), "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                     "message": a.message}
            json.dump(state, open(STATE, "w", encoding="utf-8"), indent=1)
            print("submitted new best", state)
    else:
        if merged_total < best and not a.submit:
            print("improvement available; pass --submit to submit")
        print("final best on disk:", merged_total)


if __name__ == "__main__":
    main()
