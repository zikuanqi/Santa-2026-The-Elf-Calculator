import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Refresh-only loop: discover updated datasets + pull kernels + validated merge + submit."""
import json, os, re, shutil, subprocess, sys, time

ROOT = ROOT
PY = sys.executable
LOG = os.path.join(ROOT, "work", "refresh_only.log")
STATE = os.path.join(ROOT, "submissions.json")
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")


def log(msg):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def state():
    try:
        return json.load(open(STATE, encoding="utf-8-sig"))
    except Exception:
        return {"score": 10**18}


def run(cmd, timeout):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, env=ENV, timeout=timeout)
        return p.returncode, p.stdout or "", p.stderr or ""
    except Exception as e:
        return -1, "", str(e)


def main():
    hours = float(sys.argv[1]) if len(sys.argv) > 1 else 6
    interval = int(sys.argv[2]) if len(sys.argv) > 2 else 900
    t0 = time.time()
    log(f"refresh-only start hours={hours} interval={interval}")
    while time.time() - t0 < hours * 3600:
        rc, out, err = run([PY, "-u", "-X", "utf8", os.path.join(ROOT, "scripts", "discover_datasets.py")], 3600)
        log(f"discover rc={rc} tail={(out or '').strip().splitlines()[-1:]}")
        run([PY, "-u", "-X", "utf8", os.path.join(ROOT, "scripts", "pull_kernels.py")], 1200)
        rc, out, err = run([PY, "-u", "-X", "utf8", os.path.join(ROOT, "scripts", "merge_public.py")], 3600)
        m = re.search(r"MERGED TOTAL: (\d+)", out or "")
        total = int(m.group(1)) if m else None
        ok = (total is not None) and ("bad: 0" in (out or ""))
        log(f"merge total={total} valid={ok}")
        if ok and total < state().get("score", 10**18):
            shutil.copyfile(os.path.join(ROOT, "submission_merge.csv"), os.path.join(ROOT, "submission.csv"))
            msg = f"Refresh-only {time.strftime('%Y-%m-%d %H:%M')}: {total} (verified merge)"
            rc2, sout, serr = run([PY, "-u", "-X", "utf8", os.path.join(ROOT, "scripts", "submit_alt.py"),
                                   os.path.join(ROOT, "submission.csv"), msg], 600)
            mm = re.search(r'"ref": (\d+)', sout or "")
            if mm:
                json.dump({"score": total, "ref": int(mm.group(1)),
                           "time": time.strftime("%Y-%m-%d %H:%M:%S"), "message": msg},
                          open(STATE, "w", encoding="utf-8"), indent=1)
                log(f"SUBMITTED ref={mm.group(1)} score={total}")
            else:
                log(f"submit failed {(sout or '')[-200:]}")
        time.sleep(interval)
    log("refresh-only done")


if __name__ == "__main__":
    main()
