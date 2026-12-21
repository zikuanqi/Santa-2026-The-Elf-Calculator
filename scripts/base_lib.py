"""Hidden-base detection library (adapted from public santa-2026-tools, Apache-2.0)."""
import math
from math import gcd

QMAX = 64
KMAX = 4096
RMAX = 1 << 16
RELSHIFT = 8
GMIN_BITS = 12
MIN_GAIN = 16.0


def convergents(a, b, qmax, pmax):
    p0, q0, p1, q1 = 0, 1, 1, 0
    x, y = b, a
    out = []
    while y:
        c = x // y
        x, y = y, x - c * y
        p0, p1 = p1, c * p1 + p0
        q0, q1 = q1, c * q1 + q0
        if q1 > qmax or p1 > pmax:
            break
        out.append((p1, q1))
    return out


def explain(t, B, rmax=RMAX, kmax=KMAX):
    if B <= 1:
        return None
    k = (t + B // 2) // B
    if k < 1:
        return None
    if k > kmax:
        if t % B == 0 and k < (1 << 24):
            return k, 0
        return None
    r = t - k * B
    if abs(r) > min(rmax, max(64, B >> RELSHIFT)):
        return None
    return k, r


def support(T, B, rmax=RMAX):
    s = {}
    for t in T:
        e = explain(t, B, rmax)
        if e:
            s[t] = e
    return s


def candidates(T, rmax=RMAX, qmax=QMAX):
    T = sorted(set(T))
    cands = set()
    n = len(T)
    for i in range(n):
        for j in range(i + 1, n):
            a, b = T[i], T[j]
            for p, q in convergents(a, b, qmax, KMAX):
                if p == q:
                    continue
                lo = max(-(-(a - rmax) // q), -(-(b - rmax) // p))
                hi = min((a + rmax) // q, (b + rmax) // p)
                if lo > hi or hi < 2:
                    continue
                best = None
                for B in {lo, hi, max(lo, min(hi, a // q)), max(lo, min(hi, b // p)),
                          max(lo, min(hi, (a + b) // (p + q)))}:
                    c = abs(a - q * B) + abs(b - p * B)
                    if best is None or c < best[0]:
                        best = (c, B)
                B = best[1]
                if B >= 2 and (q > 1 or p > 1):
                    cands.add(B)
            g = gcd(a, b)
            if g.bit_length() >= GMIN_BITS and g != a and g < a:
                cands.add(g)
    return cands


def info_gain(t, B, k, r):
    return math.log2(t) - math.log2(k) - math.log2(2 * abs(r) + 1) - 1


def base_gain(B, sp, covered=()):
    best = {}
    for t, (k, r) in sp.items():
        if t in covered:
            continue
        best[k] = max(best.get(k, 0.0), info_gain(t, B, k, r))
    return sum(best.values()) - math.log2(B)


def n_mult(sp, covered=()):
    return len({k for t, (k, r) in sp.items() if t not in covered})


def detect(S, T, LIM=None, rmax=RMAX, qmax=QMAX, min_support=2, min_gain=None):
    Tn = sorted(set(T) - set(S))
    if len(Tn) < 2:
        return []
    cs = candidates(Tn, rmax, qmax)
    scored = []
    for B in cs:
        sp = support(Tn, B, rmax)
        sp = {t: kr for t, kr in sp.items() if info_gain(t, B, *kr) > 0}
        if n_mult(sp) < min_support or all(k == 1 for k, r in sp.values()):
            continue
        scored.append((B, sp))
    chosen = []
    covered = set()
    while scored:
        mg = MIN_GAIN if min_gain is None else min_gain
        scored.sort(key=lambda x: -base_gain(x[0], x[1], covered))
        B, sp = scored[0]
        if n_mult(sp, covered) < min_support or base_gain(B, sp, covered) < mg:
            break
        chosen.append((B, sp))
        covered |= set(sp)
        scored = [x for x in scored[1:] if not (x[0] % B == 0 or B % x[0] == 0) or n_mult(x[1], covered) >= min_support]
    return chosen
