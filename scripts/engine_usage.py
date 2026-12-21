import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import re, glob, os
os.chdir(ROOT)
files = glob.glob("public/**/*.cpp", recursive=True)
for f in files:
    s = open(f, encoding="utf-8", errors="ignore").read()
    hits = re.findall(r"(?:usage|Usage|USAGE)[^\n\"]*", s)
    argvs = re.findall(r"(--[a-zA-Z_]+)", s)
    print("==", f, "lines", s.count("\n"))
    print("   args:", sorted(set(argvs))[:30])
    for h in hits[:4]:
        print("   ", h[:200])
