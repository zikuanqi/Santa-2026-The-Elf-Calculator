import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import os, sys, json, subprocess, time, csv, io, re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta

ROOT = ROOT
OUTDIR = os.path.join(ROOT, "public", "kernels")
STATE = os.path.join(ROOT, "kernel_pull_state.json")
os.makedirs(OUTDIR, exist_ok=True)
env = dict(os.environ, PYTHONIOENCODING="utf-8")

def list_kernels(page):
    cmd = ["kaggle", "kernels", "list", "--competition", "santa-2026", "--sort-by", "dateRun",
           "--page-size", "100", "-p", str(page), "-v"]
    p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=120)
    txt = p.stdout or ""
    i = txt.find("ref,title,author,lastRunTime,totalVotes")
    if i < 0:
        return []
    rows = list(csv.DictReader(io.StringIO(txt[i:])))
    return rows

cutoff = datetime(2026, 12, 14, 12, 0, 0)  # UTC string compare
all_rows = []
for page in range(1, 12):
    rows = list_kernels(page)
    if not rows:
        break
    all_rows.extend(rows)
    last = rows[-1]["lastRunTime"][:19]
    print(f"page {page}: {len(rows)} rows, last {last}", flush=True)
    if datetime.strptime(last, "%Y-%m-%d %H:%M:%S") < cutoff:
        break

keep = []
for r in all_rows:
    try:
        t = datetime.strptime(r["lastRunTime"][:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        continue
    if t >= cutoff:
        keep.append(r)
print("candidate kernels:", len(keep), flush=True)

state = {}
if os.path.exists(STATE):
    state = json.load(open(STATE, encoding="utf-8"))

def pull(r):
    ref = r["ref"]
    name = ref.replace("/", "__")
    d = os.path.join(OUTDIR, name)
    os.makedirs(d, exist_ok=True)
    cmd = ["kaggle", "kernels", "output", ref, "-p", d, "--file-pattern", r".*\.csv$", "--force", "-q"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=180)
        files = [f for f in os.listdir(d) if f.lower().endswith(".csv")]
        return ref, p.returncode, files, (p.stderr or "")[-120:], r["lastRunTime"]
    except Exception as e:
        return ref, -1, [], str(e)[:120], r["lastRunTime"]

todo = [r for r in keep if not state.get(r["ref"]) or state[r["ref"]].get("last") != r["lastRunTime"]]
print("to pull:", len(todo), flush=True)
with ThreadPoolExecutor(max_workers=4) as ex:
    futs = {ex.submit(pull, r): r for r in todo}
    for fut in as_completed(futs):
        ref, rc, files, err, last = fut.result()
        state[ref] = {"rc": rc, "files": files, "time": time.time(), "last": last}
        print(f"{ref}: rc={rc} csv={files[:4]} {err}", flush=True)
        json.dump(state, open(STATE, "w", encoding="utf-8"))
print("done", flush=True)
