"""Power and sample size for paired (same-item) comparisons.

Why: the project keeps quoting "n>=600 pairs" and "2.5 sigma" as if they were laws. They are consequences of a
calculation nobody had written down. Paired comparisons do not depend on the absolute accuracy, only on the
discordance rate pi_d (how often the two systems disagree) and the accuracy gap delta:

    b = n*(pi_d+delta)/2 correct-only-for-A,  c = n*(pi_d-delta)/2 correct-only-for-B
    under H0: b ~ Binomial(b+c, 0.5)          <- McNemar's exact test

So this module answers three practical questions:
  smallest_n(pi_d, delta)  - how many paired items do I need to have a chance of seeing this effect?
  mde(n, pi_d)             - with the items I have, what is the smallest effect I could detect?
  se_pp(n)                 - standard error of an accuracy difference in percentage points (for quick sanity)

Everything uses the exact binomial, no normal approximation, so the answers hold at small n too.
"""
import argparse
import json
import math

TARGET_POWER = 0.80
ALPHA = 0.05


def _binom_cdf(k, n, p):
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    # iterative pmf, numerically stable for the n we care about (<= 50000)
    pmf = (1 - p) ** n
    total = pmf
    for i in range(1, k + 1):
        pmf *= (n - i + 1) / i * p / (1 - p)
        total += pmf
    return min(1.0, total)


def _crit(disc, alpha=ALPHA):
    """Two-sided exact rejection region for Binomial(disc, .5): reject when b <= lo or b >= disc - lo.

    cdf is non-decreasing in k, so the left tail is significant for every k up to some largest k0; we walk up until
    the tail stops being significant and keep the last k that was. lo == -1 means the left side never rejects.
    """
    lo = -1
    for k in range(0, disc // 2 + 1):
        if _binom_cdf(k, disc, 0.5) <= alpha / 2:
            lo = k
        else:
            break
    return lo


def power(n, pi_d, delta, alpha=ALPHA):
    """Probability of detecting a true accuracy gap `delta` with n paired items and discordance `pi_d`."""
    disc = max(2, int(round(n * pi_d)))
    if delta <= 0:
        return alpha
    p1 = (pi_d + delta) / (2 * pi_d)
    p1 = min(0.999, max(0.001, p1))
    lo = _crit(disc, alpha)
    p_lo = _binom_cdf(lo, disc, p1) if lo >= 0 else 0.0
    p_hi = 1 - _binom_cdf(disc - lo - 1, disc, p1)
    return round(min(1.0, p_lo + p_hi), 4)


def smallest_n(pi_d, delta, target=TARGET_POWER, alpha=ALPHA, hi=60000):
    """Smallest number of paired items reaching `target` power. Returns None if not reached below `hi`."""
    lo, best = 8, None
    while lo <= hi:
        mid = (lo + hi) // 2
        if power(mid, pi_d, delta, alpha) >= target:
            best = mid
            hi = mid - 1
        else:
            lo = mid + 1
    return best


def mde(n, pi_d, target=TARGET_POWER, alpha=ALPHA):
    """Smallest accuracy gap detectable at `target` power with n items. Grid search in 0.25pp steps.

    With no discordant pairs (pi_d<=0) the two systems never disagree, so the detectable difference is
    0.0 — guarded to avoid a divide-by-zero inside `power`."""
    if pi_d <= 0:
        return 0.0
    step = 0.0025
    d = step
    while d < 0.5:
        if power(n, pi_d, d, alpha) >= target:
            return round(d, 4)
        d += step
    return None


def se_pp(n):
    """SE of an accuracy difference in percentage points, worst case (p=.5): 100*sqrt(2*0.25/n)=70.7/sqrt(n)."""
    return round(70.71 / math.sqrt(n), 3)


def n_for_ci(half_width, p=0.5, z=1.959964):
    """Items needed so a single accuracy estimate has a +/- `half_width` normal-approximation CI.

    This is the *description* question ("how good is it?"), as opposed to smallest_n which is the *comparison*
    question ("is A better than B?"). Sizing an evaluation set needs both answers; they are not the same number.
    """
    if not (0 < half_width < 1) or not (0 < p < 1):
        raise ValueError("half_width and p must be in (0,1)")
    return int(math.ceil(z * z * p * (1 - p) / (half_width * half_width)))


def table(pi_ds=(0.05, 0.10, 0.20, 0.30), deltas=(0.02, 0.03, 0.05, 0.08), target=TARGET_POWER):
    rows = []
    for pi_d in pi_ds:
        for delta in deltas:
            rows.append({"pi_d": pi_d, "delta_pp": round(delta * 100, 2),
                         "n_required": smallest_n(pi_d, delta, target)})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="Exact paired-comparison power / sample size (McNemar).")
    ap.add_argument("--n", type=int, help="items you have: report the minimum detectable effect")
    ap.add_argument("--pi-d", type=float, default=0.10, help="discordance rate (default .10)")
    ap.add_argument("--delta", type=float, help="effect to detect, e.g. 0.03 for a 3pp gap")
    ap.add_argument("--target", type=float, default=TARGET_POWER)
    ap.add_argument("--table", action="store_true", help="print the pi_d x delta requirement grid")
    ap.add_argument("--ci", type=float, help="half-width in pp (e.g. 3 for +/-3pp): items needed to describe accuracy")
    ns = ap.parse_args(argv)
    out = {}
    if ns.n:
        _m = mde(ns.n, ns.pi_d, ns.target)
        out["mde_at_n"] = {"n": ns.n, "pi_d": ns.pi_d, "mde_pp": round((_m or 0) * 100, 2),
                           "se_pp": se_pp(ns.n), "power_at_mde": power(ns.n, ns.pi_d, _m) if _m else None}
    if ns.delta:
        out["n_required"] = {"pi_d": ns.pi_d, "delta_pp": round(ns.delta * 100, 2),
                             "n": smallest_n(ns.pi_d, ns.delta, ns.target)}
    if ns.ci:
        out["n_for_ci"] = {"half_width_pp": ns.ci, "n": n_for_ci(ns.ci / 100.0)}
    if ns.table:
        out["table"] = table(target=ns.target)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
