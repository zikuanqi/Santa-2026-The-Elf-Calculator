import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, os, sys
import requests

OUT = ROOT
BASE = "https://www.kaggle.com/api/v1"
COMP = "santa-2026"

r = requests.get(f"{BASE}/competitions/{COMP}/hackathon-overview", timeout=60)
print("overview", r.status_code)
data = r.json()
json.dump(data, open(os.path.join(OUT, "kaggle_pages.json"), "w", encoding="utf-8"), indent=2)

pages = data.get("pages", [])
print("n pages:", len(pages))
for p in pages:
    name = p.get("name") or f"page_{p.get('id')}"
    content = p.get("content") or ""
    fn = os.path.join(OUT, f"kaggle_page_{name}.md")
    open(fn, "w", encoding="utf-8").write(content)
    print(f"  {name:40s} len={len(content):6d} title={p.get('postTitle')}")
print("keys:", list(data.keys()))
