import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, glob, os, sys

for nb in glob.glob(os.path.join(ROOT, 'public', 'kernel_src', '**', '*.ipynb'), recursive=True):
    out = nb[:-6] + ".txt"
    try:
        j = json.load(open(nb, encoding="utf-8"))
    except Exception as e:
        print("ERR", nb, e); continue
    lines = []
    for c in j.get("cells", []):
        src = "".join(c.get("source", []))
        if c.get("cell_type") == "markdown":
            lines.append("\n# === MARKDOWN ===\n" + src)
        else:
            lines.append("\n# === CODE ===\n" + src)
    open(out, "w", encoding="utf-8").write("\n".join(lines))
    print(os.path.basename(out), len("\n".join(lines)))
