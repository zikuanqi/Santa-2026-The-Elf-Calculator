import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, re, os

ROOT = ROOT
nb = json.load(open(os.path.join(ROOT, r"public\kernel_src\leoprovorov__engine-race\engine-race-triwalk-vs-value-set-lns.ipynb"), encoding="utf-8"))
src = "".join("".join(c.get("source", [])) + "\n" for c in nb["cells"] if c.get("cell_type") == "code")
for name in ["TRI_CPP", "LNS_CPP"]:
    marker = name + " = r'''"
    i = src.find(marker)
    if i < 0:
        print("missing", name)
        continue
    start = i + len(marker)
    end = src.find("'''", start)
    code = src[start:end]
    out = os.path.join(ROOT, "public", "method_outputs", "engine_race_" + name.lower() + ".cpp")
    open(out, "w", encoding="utf-8", newline="\n").write(code)
    print(name, "extracted", len(code), "->", out)

for m in re.finditer(r"(LNS_FLAGS|TRI_FLAGS)[^\n]*", src):
    print(m.group(0)[:400])
for m in re.finditer(r"[^\n]*lns[^\n]*", src):
    t = m.group(0)
    if "--" in t:
        print("INV", t[:300])
