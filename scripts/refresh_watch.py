import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Periodic public-frontier watcher.

Every `interval` seconds: re-download the key public program datasets, rebuild the
validated merge, and if the total is strictly better than submissions.json's score,
submit via submit_alt.py and update submissions.json. Logs to work/refresh_watch.log.

Usage: python refresh_watch.py [--duration 7200] [--interval 600]
"""
import argparse, json, os, re, subprocess, sys, time

ROOT = ROOT
PY = sys.executable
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
LOG = os.path.join(ROOT, "work", "refresh_watch.log")
STATE = os.path.join(ROOT, "submissions.json")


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=int, default=7200)
    ap.add_argument("--interval", type=int, default=600)
    ap.add_argument("--ids", default="")
    a = ap.parse_args()
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    t0 = time.time()
    cycle = 0
    log(f"watcher start duration={a.duration}s interval={a.interval}s")
    while time.time() - t0 < a.duration:
        cycle += 1
        log(f"cycle {cycle}: downloading key datasets")
        try:
            r = subprocess.run([PY, "-X", "utf8", os.path.join(ROOT, "scripts", "download_public.py")] + KEY_DATASETS,
                               capture_output=True, text=True, env=env, timeout=1200)
            log(f"download rc={r.returncode}")
        except Exception as e:
            log(f"download error {e}")
        try:
            r = subprocess.run([PY, "-X", "utf8", os.path.join(ROOT, "scripts", "pull_kernels.py")],
                               capture_output=True, text=True, env=env, timeout=900)
            log(f"kernels rc={r.returncode}")
        except Exception as e:
            log(f"kernels error {e}")
        try:
            r = subprocess.run([PY, "-X", "utf8", os.path.join(ROOT, "scripts", "merge_public.py")],
                               capture_output=True, text=True, env=env, timeout=900)
            m = re.search(r"MERGED TOTAL: (\d+)", r.stdout or "")
            total = int(m.group(1)) if m else None
            log(f"merge total={total} bad_check={'bad: 0' in (r.stdout or '')}")
        except Exception as e:
            log(f"merge error {e}")
            total = None
        st = state()
        if total is not None and total < st.get("score", 10**18) and "bad: 0" in (r.stdout or ""):
            import shutil
            shutil.copyfile(os.path.join(ROOT, "submission_merge.csv"), os.path.join(ROOT, "submission.csv"))
            msg = f"Public frontier refresh: {total} (auto, verified merge)"
            log(f"submitting new best {total} (was {st.get('score')})")
            r2 = subprocess.run([PY, "-u", "-X", "utf8", os.path.join(ROOT, "scripts", "submit_alt.py"),
                                 os.path.join(ROOT, "submission.csv"), msg],
                                capture_output=True, text=True, env=env, timeout=600)
            mm = re.search(r'"ref": (\d+)', r2.stdout or "")
            if mm:
                json.dump({"score": total, "ref": int(mm.group(1)),
                           "time": time.strftime("%Y-%m-%d %H:%M:%S"), "message": msg},
                          open(STATE, "w", encoding="utf-8"), indent=1)
                log(f"submitted ref={mm.group(1)} score={total}")
            else:
                log(f"submit failed: {(r2.stdout or '')[-200:]} {(r2.stderr or '')[-200:]}")
        else:
            log(f"no improvement (best {st.get('score')})")
        sleep = max(0, a.interval - (time.time() - t0) % a.interval)
        if time.time() - t0 + sleep >= a.duration:
            break
        time.sleep(a.interval)
    log("watcher done")


if __name__ == "__main__":
    main()
