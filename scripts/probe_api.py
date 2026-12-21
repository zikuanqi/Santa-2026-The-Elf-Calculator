import re, glob, os
import requests

base = r"D:\anaconda\Lib\site-packages\kagglesdk\competitions"
for sub in ["services", "types"]:
    for p in glob.glob(os.path.join(base, sub, "*.py")):
        src = open(p, encoding="utf-8").read()
        if sub == "services":
            ms = re.findall(r"def (\w+)\(self", src)
            print("==", os.path.basename(p), "methods:", ", ".join(ms))
        else:
            paths = re.findall(r"path = '([^']+)'", src)
            if paths:
                print("==", os.path.basename(p), "paths:", paths)

TOKEN = os.environ.get("KAGGLE_KEY", "")
# The token used before may be in env; fall back to reading kaggle config
if not TOKEN:
    import json
    cfg = os.path.join(os.path.expanduser("~"), ".kaggle", "kaggle.json")
    print("config exists:", os.path.exists(cfg))
print("env user set:", bool(os.environ.get("KAGGLE_USERNAME")), "key set:", bool(TOKEN))

H = {"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}
BASE = "https://www.kaggle.com/api/v1"
COMP = "santa-2026"
for suffix in ["hackathon-overview", "hackathon-tracks", "hackathon-write-ups"]:
    try:
        r = requests.get(f"{BASE}/competitions/{COMP}/{suffix}", headers=H, timeout=30)
        print(suffix, r.status_code, r.text[:400].replace("\n", " "))
    except Exception as e:
        print(suffix, "ERR", e)
