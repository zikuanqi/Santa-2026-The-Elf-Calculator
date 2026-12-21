import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, subprocess, os, sys, time

ROOT = ROOT
DATA = os.path.join(ROOT, "data")
SUB = os.path.join(ROOT, "submission_merge.csv")


def load_puzzles():
    P = {}
    with open(os.path.join(DATA, "puzzles.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            P[r["id"]] = dict(
                id=r["id"], starts=json.loads(r["starting_values"]),
                targets=json.loads(r["targets"]), limit=int(r["value_limit"]),
                registers=int(r["registers"]))
    return P


def load_sub(path):
    S = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            S[r["id"]] = json.loads(r["program"])
    return S


def block(p, prog):
    parts = ["P", p["id"], str(len(p["starts"]))] + [str(x) for x in p["starts"]]
    parts += [str(len(p["targets"]))] + [str(x) for x in p["targets"]]
    parts += [str(p["limit"]), str(p["registers"]), str(len(prog))]
    lines = [" ".join(parts)] + ["%s %d %d %d" % tuple(x) for x in prog]
    return "\n".join(lines) + "\n"


def parse_results(text):
    res = {}
    lines = text.split("\n")
    k = 0
    while k < len(lines):
        ln = lines[k].split()
        if ln and ln[0] == "R":
            pid = ln[1]
            n = int(ln[3])
            prog = []
            for t in range(n):
                op, i, j, d = lines[k + 1 + t].split()
                prog.append([op, int(i), int(j), int(d)])
            res[pid] = prog
            k += n + 1
        else:
            k += 1
    return res


if __name__ == "__main__":
    engine = sys.argv[1] if len(sys.argv) > 1 else "hyperwalk"
    pid = sys.argv[2] if len(sys.argv) > 2 else "scored_0004"
    secs = sys.argv[3] if len(sys.argv) > 3 else "5"
    P = load_puzzles()
    S = load_sub(SUB)
    inp = block(P[pid], S[pid])
    root_wsl = ("/mnt/" + ROOT[0].lower() + ROOT[2:].replace("\\", "/")) if (len(ROOT) > 2 and ROOT[1] == ":") else ROOT.replace("\\", "/")
    cmd = ["wsl", "-d", os.environ.get("WSL_DISTRO", "Ubuntu-24.04"), "--", f"{root_wsl}/bin_linux/{engine}",
           "--time", secs, "--seed", "1"]
    t0 = time.time()
    p = subprocess.run(cmd, input=inp, capture_output=True, text=True, timeout=int(secs) * 4 + 120)
    print("rc", p.returncode, "elapsed", round(time.time() - t0, 1), "s; stderr:", p.stderr[-500:])
    out = p.stdout
    print("stdout head:", out[:300].replace("\n", " | "))
    res = parse_results(out)
    print("results:", {k: len(v) for k, v in res.items()}, "orig len", len(S[pid]))
