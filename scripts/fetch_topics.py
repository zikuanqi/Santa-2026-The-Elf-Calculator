import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, os, sys, time
import requests

OUT = os.path.join(ROOT, 'topics')
os.makedirs(OUT, exist_ok=True)
tok = open(os.path.expanduser(r"~\.kaggle\access_token"), encoding="utf-8").read().strip()
H = {"Authorization": f"Bearer {tok}"}
BASE = "https://www.kaggle.com/api/v1/competitions/santa-2026"

# list all topics (paginate)
topics = []
page = 1
while True:
    r = requests.get(f"{BASE}/topics", headers=H, timeout=60,
                     params={"page": page, "sortBy": "hot"})
    if r.status_code != 200:
        print("topics err", r.status_code, r.text[:200])
        break
    j = r.json()
    ts = j.get("topics", [])
    if not ts:
        break
    topics.extend(ts)
    print("page", page, "got", len(ts), "total", len(topics), "keys", list(j.keys()))
    if len(ts) < 20:
        break
    page += 1
    if page > 18:
        break

json.dump(topics, open(os.path.join(OUT, "topics.json"), "w", encoding="utf-8"), indent=1)
print("total topics:", len(topics))
for t in topics[:60]:
    tid = t.get("id")
    print(tid, "|", (t.get("title") or "")[:90], "| votes", t.get("votes"), "| msgs", t.get("totalMessages"))

# fetch messages for a chosen set
want = set(sys.argv[1:]) if len(sys.argv) > 1 else set()
# default: fetch all topics' messages? too many; fetch listed top 30
if not want:
    want = {str(t.get("id")) for t in topics[:40]}

for t in topics:
    tid = t.get("id")
    if str(tid) not in want:
        continue
    fn = os.path.join(OUT, f"{tid}.json")
    if os.path.exists(fn):
        continue
    try:
        r = requests.get(f"{BASE}/topics/{tid}/messages", headers=H, timeout=60)
        if r.status_code == 200:
            json.dump(r.json(), open(fn, "w", encoding="utf-8"), indent=1)
            print("saved", tid, r.text[:80].replace("\n", " "))
        else:
            print("msg err", tid, r.status_code, r.text[:120])
    except Exception as e:
        print("msg exception", tid, e)
    time.sleep(0.3)
