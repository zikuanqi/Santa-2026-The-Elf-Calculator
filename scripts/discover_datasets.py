import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""Discover all recently-updated public Santa 2026 datasets and download new/changed ones.

Uses `kaggle datasets list -s santa-2026 --sort-by updated` to find datasets and
downloads any whose lastUpdated timestamp changed since the last run into
public/<owner__slug>/ so merge_public.py can pick up their program CSVs.
State: dataset_watch_state.json (ref -> lastUpdated).
"""
import csv, io, json, os, subprocess, sys, time

ROOT = ROOT
STATE = os.path.join(ROOT, "dataset_watch_state.json")
PUB = os.path.join(ROOT, "public")
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")


def list_datasets():
    rows = []
    for page in range(1, 5):
        try:
            p = subprocess.run(["kaggle", "datasets", "list", "-s", "santa-2026", "--sort-by", "updated",
                                "--page-size", "100", "-p", str(page), "-v"],
                               capture_output=True, text=True, env=ENV, timeout=120)
        except Exception:
            break
        txt = p.stdout or ""
        i = txt.find("ref,title,size,lastUpdated")
        if i < 0:
            break
        part = list(csv.DictReader(io.StringIO(txt[i:])))
        if not part:
            break
        rows.extend(part)
        if len(part) < 100:
            break
    return rows


def main():
    state = {}
    if os.path.exists(STATE):
        try:
            state = json.load(open(STATE, encoding="utf-8"))
        except Exception:
            state = {}
    rows = list_datasets()
    todo = []
    for r in rows:
        ref = r.get("ref")
        upd = r.get("lastUpdated") or r.get("lastupdated")
        if not ref or not upd:
            continue
        if upd[:19] < "2026-12-14 00:00:00":
            continue
        try:
            size = int(float(r.get("size", 0)))
        except Exception:
            size = 0
        if size > 30_000_000:
            continue
        key = ref.split("/")[-1]
        if state.get(ref) == upd:
            continue
        todo.append((ref, key, upd))
    print(f"datasets listed={len(rows)} to_update={len(todo)}", flush=True)
    for ref, key, upd in todo:
        dest = os.path.join(PUB, key)
        os.makedirs(dest, exist_ok=True)
        t0 = time.time()
        try:
            p = subprocess.run(["kaggle", "datasets", "download", "-d", ref, "-p", dest, "--unzip", "--force", "-q"],
                               capture_output=True, text=True, env=ENV, timeout=600)
            rc = p.returncode
        except Exception as e:
            rc = -1
            print("ERR", ref, e, flush=True)
        print(f"{ref}: rc={rc} ({time.time()-t0:.0f}s)", flush=True)
        ok = rc == 0
        if not ok:
            # kaggle CLI sometimes returns non-zero after a successful download/unzip.
            # Accept the update when the destination already has non-empty files.
            try:
                ok = any(os.path.getsize(os.path.join(dest, f)) > 0 for f in os.listdir(dest))
            except Exception:
                ok = False
        if ok:
            state[ref] = upd
            json.dump(state, open(STATE, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
