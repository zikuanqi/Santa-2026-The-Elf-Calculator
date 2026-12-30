import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import os, sys, json, time, csv, glob, collections
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from elfcore import simulate, write_submission_csv

OUT = ROOT
DATA = os.path.join(OUT, "data")
PUB = os.path.join(OUT, "public")
CACHE = os.path.join(OUT, "work", "merge_cache.json")
USE_CACHE = "--no-cache" not in sys.argv

# ---- load puzzles ----
puzzles = {}
with open(os.path.join(DATA, "puzzles.csv"), encoding="utf-8") as f:
    for r in csv.DictReader(f):
        puzzles[r["id"]] = {
            "starting_values": json.loads(r["starting_values"]),
            "targets": json.loads(r["targets"]),
            "value_limit": int(r["value_limit"]),
            "registers": int(r["registers"]),
        }
print("puzzles:", len(puzzles))


def try_program(pid, prog, best):
    """Validate and possibly store. Returns True if improved."""
    p = puzzles[pid]
    try:
        ok, msg, regs, produced, n = simulate(
            p["starting_values"], p["value_limit"], prog, p["registers"], p["targets"])
    except Exception as e:
        return False, 0, f"exception: {e}"
    if not ok:
        return False, n, msg
    cur = best.get(pid)
    if cur is None or n < cur[0]:
        best[pid] = (n, prog)
        return True, n, ""
    return False, n, ""


def iter_program_csvs():
    for path in glob.glob(os.path.join(PUB, "**", "*.csv"), recursive=True):
        rel = os.path.relpath(path, OUT)
        try:
            st = os.stat(path)
            fp = [st.st_size, st.st_mtime_ns]
        except OSError:
            continue
        if seen.get(rel) == fp:
            continue
        try:
            with open(path, encoding="utf-8", newline="") as f:
                rd = csv.reader(f)
                header = next(rd, None)
                if not header or "id" not in [h.strip() for h in header] or "program" not in [h.strip() for h in header]:
                    seen[rel] = fp
                    continue
                idx = {h.strip(): i for i, h in enumerate(header)}
                yield path, rd, idx, rel, fp
        except Exception as e:
            print("skip", path, e)
            continue


# ---- load previous best (validated) from cache, then validate only new/changed files ----
best = {}
seen = {}
if USE_CACHE and os.path.exists(CACHE):
    try:
        c = json.load(open(CACHE, encoding="utf-8"))
        seen = c.get("seen", {})
        for pid, v in c.get("best", {}).items():
            if pid in puzzles:
                best[pid] = (v[0], v[1])
        print(f"cache: {len(seen)} files seen, {len(best)} puzzles cached, total={sum(v[0] for v in best.values())}")
    except Exception as e:
        print("cache load failed:", e)
        best, seen = {}, {}

src_total = collections.defaultdict(lambda: [0, 0])  # path -> [sum_len, valid_count]
t0 = time.time()
for path, rd, idx, rel, fp in iter_program_csvs():
    added = 0
    valid = 0
    for row in rd:
        if len(row) <= max(idx["id"], idx["program"]):
            continue
        pid = row[idx["id"]].strip()
        if pid not in puzzles:
            continue
        prog_s = row[idx["program"]].strip()
        if not prog_s:
            continue
        try:
            prog = json.loads(prog_s)
        except Exception:
            continue
        if not isinstance(prog, list) or (prog and not isinstance(prog[0], list)):
            continue
        ok, n, msg = try_program(pid, prog, best)
        if msg == "" or ok:
            valid += 1
        src_total[rel][0] += n
        src_total[rel][1] += 1
        if ok:
            added += 1
    print(f"{rel}: rows={src_total[rel][1]} valid={valid} improved={added} elapsed={time.time()-t0:.0f}s")
    seen[rel] = fp

# sample submission fallback
with open(os.path.join(DATA, "sample_submission.csv"), encoding="utf-8") as f:
    for r in csv.DictReader(f):
        pid = r["id"]
        if pid not in puzzles:
            continue
        prog = json.loads(r["program"])
        ok, n, msg = try_program(pid, prog, best)
        if ok:
            print("sample improved", pid, n)
        elif pid not in best:
            print("WARNING sample invalid", pid, msg)

missing = [pid for pid in puzzles if pid not in best]
print("missing:", missing[:10], "count", len(missing))
total = sum(v[0] for v in best.values())
print("MERGED TOTAL:", total, "puzzles", len(best))

ids = sorted(puzzles)
programs = {pid: best[pid][1] for pid in ids}
# final full replay check
bad = 0
tot2 = 0
for pid in ids:
    p = puzzles[pid]
    ok, msg, regs, produced, n = simulate(p["starting_values"], p["value_limit"], programs[pid], p["registers"], p["targets"])
    if not ok:
        bad += 1
        print("FINAL BAD", pid, msg)
    tot2 += n
print("final check total:", tot2, "bad:", bad)

write_submission_csv(os.path.join(OUT, "submission_merge.csv"), programs, ids)
json.dump({pid: best[pid][0] for pid in ids}, open(os.path.join(OUT, "merge_lengths.json"), "w"), indent=1)
if USE_CACHE:
    try:
        tmp = CACHE + ".tmp"
        json.dump({"seen": seen, "best": {pid: [best[pid][0], best[pid][1]] for pid in ids}},
                  open(tmp, "w", encoding="utf-8"), separators=(",", ":"))
        os.replace(tmp, CACHE)
        print("wrote cache", CACHE)
    except Exception as e:
        print("cache write failed:", e)
print("wrote submission_merge.csv")
