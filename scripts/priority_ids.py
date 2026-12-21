import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, os, sys
import pandas as pd

ROOT = ROOT

def load_sub(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[r["id"]] = len(json.loads(r["program"]))
    return out

cur = load_sub(os.path.join(ROOT, "submission_merge.csv"))
old = load_sub(os.path.join(ROOT, "public", "santa-2026-two-program-lineages", "best_programs.csv"))
older = load_sub(os.path.join(ROOT, "public", "santa-2026-ice-and-fire-programs", "snapshots", "2026-12-08a.csv"))

changed = sorted([k for k in cur if cur[k] < old.get(k, 10**9)], key=lambda k: -(old.get(k, 0) - cur[k]))
print("changed since two-lineages build:", len(changed), "total saved", sum(old[k] - cur[k] for k in changed))
print("top:", [(k, old[k], cur[k]) for k in changed[:20]])
open(os.path.join(ROOT, "work", "ids_hot.txt"), "w").write("\n".join(changed) + "\n")

ps = pd.read_csv(os.path.join(ROOT, "public", "santa-2026-two-program-lineages", "puzzle_stats.csv"))
recent = ps[ps["moves_7d"] > 0].sort_values("last_move_utc", ascending=False)
print("moved in 7d:", len(recent))
open(os.path.join(ROOT, "work", "ids_recent7d.txt"), "w").write("\n".join(recent["id"].tolist()) + "\n")

wall = ps[ps["at_wall"] == 1].sort_values("gap_to_lower_bound", ascending=False)
print("at_wall:", len(wall))
open(os.path.join(ROOT, "work", "ids_wall.txt"), "w").write("\n".join(wall["id"].tolist()) + "\n")

changed8 = sorted([k for k in cur if k in older and cur[k] < older[k]], key=lambda k: -(older[k] - cur[k]))
print("changed since Dec 8:", len(changed8), "total saved", sum(older[k] - cur[k] for k in changed8))
open(os.path.join(ROOT, "work", "ids_changed8.txt"), "w").write("\n".join(changed8) + "\n")

# long-for-family slack ranking (top 200)
ot = pd.read_csv(os.path.join(ROOT, "public", "santa-2026-two-program-lineages", "open_targets.csv"))
long_ids = ot.sort_values("slack", ascending=False)["id"].tolist()
open(os.path.join(ROOT, "work", "ids_slack.txt"), "w").write("\n".join(long_ids) + "\n")
print("slack file written, top:", long_ids[:10])
