import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, csv, math, collections
from itertools import combinations

DATA = os.path.join(ROOT, 'data')


def load_practice():
    rows = []
    with open(f"{DATA}\\practice_puzzles.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            r["starting_values"] = json.loads(r["starting_values"])
            r["targets"] = json.loads(r["targets"])
            r["value_limit"] = int(r["value_limit"])
            rows.append(r)
    return rows


def load_scored():
    rows = []
    with open(f"{DATA}\\puzzles.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            r["starting_values"] = json.loads(r["starting_values"])
            r["targets"] = json.loads(r["targets"])
            r["value_limit"] = int(r["value_limit"])
            rows.append(r)
    return rows


def detect_bases(targets, qmax=24, rmax_bits=20, min_hits=4, max_bases=20):
    """Find B such that many targets t satisfy t = q*B + r, small |r| and q<=qmax."""
    ts = sorted(set(targets))
    cand = collections.Counter()
    n = len(ts)
    for i in range(n):
        ti = ts[i]
        for j in range(i + 1, n):
            tj = ts[j]
            for qi in range(1, qmax + 1):
                B = ti // qi
                if B <= 1:
                    continue
                # check remainder of tj
                qj = (tj + B // 2) // B
                if qj < 1 or qj > qmax:
                    continue
                r = tj - qj * B
                if abs(r) < (1 << rmax_bits):
                    cand[B] += 1
    # score bases by counting targets with small remainder
    scored = []
    for B, _ in cand.most_common(5000):
        hits = 0
        qs = set()
        for t in ts:
            q = (t + B // 2) // B
            if 1 <= q <= qmax:
                r = t - q * B
                if abs(r) < (1 << rmax_bits):
                    hits += 1
                    qs.add(q)
        if hits >= min_hits:
            scored.append((hits, B.bit_length(), B, len(qs)))
    scored.sort(reverse=True)
    # dedupe near-multiples of B (kB)
    out = []
    for hits, bl, B, nq in scored:
        if any(abs(B - ob) < max(64, ob // 1000) for _, _, ob, _ in out):
            continue
        out.append((hits, bl, B, nq))
        if len(out) >= max_bases:
            break
    return out


if __name__ == "__main__":
    rows = load_practice()
    fams = collections.defaultdict(list)
    for r in rows:
        fams[r["family"]].append(r)
    for fam in ["shared", "multiplicative", "independent", "mixed", "tiny"]:
        print("\n=== family", fam)
        for r in fams[fam][:6]:
            bases = detect_bases(r["targets"])
            print(r["id"], "nT", len(r["targets"]), "bases:", [(h, bl, b, nq) for h, bl, b, nq in bases[:6]])
