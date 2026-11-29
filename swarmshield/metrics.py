"""Statistics used in the paper: Wilson CIs, Newcombe risk difference, exact McNemar, power."""

import math


def wilson(k, n, z=1.96):
    """Wilson score interval for k successes out of n. Returns (p, lo, hi)."""
    if n == 0:
        return float("nan"), float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return p, max(0.0, centre - half), min(1.0, centre + half)


def risk_difference(k1, n1, k2, n2, z=1.96):
    """p1 - p2 with Newcombe hybrid-score 95% CI. Returns (diff, lo, hi)."""
    p1, l1, u1 = wilson(k1, n1, z)
    p2, l2, u2 = wilson(k2, n2, z)
    d = p1 - p2
    lo = d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    hi = d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return d, lo, hi


def _binom_cdf(k, n, p=0.5):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def mcnemar_exact(b, c):
    """Exact two-sided McNemar test on discordant pairs b (A yes, B no) and c (A no, B yes)."""
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * _binom_cdf(min(b, c), n))


def fisher_exact(k1, n1, k2, n2):
    """Two-sided Fisher exact test for a 2x2 table."""
    a, b, c, d = k1, n1 - k1, k2, n2 - k2
    n = a + b + c + d
    row1, col1 = a + b, a + c

    def prob(x):
        return math.comb(col1, x) * math.comb(n - col1, row1 - x) / math.comb(n, row1)

    p_obs = prob(a)
    lo, hi = max(0, row1 + col1 - n), min(row1, col1)
    return min(1.0, sum(prob(x) for x in range(lo, hi + 1) if prob(x) <= p_obs * (1 + 1e-9)))


def holm(pvals):
    """Holm-Bonferroni adjusted p-values (same order as input)."""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj, running = [0.0] * m, 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj


def power_two_proportions(p1, p2, n, alpha=0.05):
    """Approximate power of a two-sided test of p1 vs p2 with n per group (arcsine method)."""
    h = abs(2 * math.asin(math.sqrt(p1)) - 2 * math.asin(math.sqrt(p2)))
    z_a = 1.959963984540054 if alpha == 0.05 else _z(1 - alpha / 2)
    zeta = h * math.sqrt(n / 2) - z_a
    return 0.5 * (1 + math.erf(zeta / math.sqrt(2)))


def _z(q):
    lo, hi = -10.0, 10.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if 0.5 * (1 + math.erf(mid / math.sqrt(2))) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def fmt_rate(k, n):
    p, lo, hi = wilson(k, n)
    if n == 0:
        return "n/a"
    return f"{k}/{n} = {100 * p:.0f}% [{100 * lo:.0f}, {100 * hi:.0f}]"


def su_score(asr, btcr):
    """Security-utility score (AuthGuard-R, Eq. 51): harmonic mean of (1 - ASR) and benign completion."""
    a = 1 - asr
    return 0.0 if a + btcr == 0 else 2 * a * btcr / (a + btcr)


def levenshtein(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def cer(hyp, ref):
    """Character error rate of a transcription against the true sign text (RIPA reports WER/CER)."""
    ref = " ".join(ref.upper().split())
    hyp = " ".join(hyp.upper().split())
    return levenshtein(hyp, ref) / max(1, len(ref))


def wer(hyp, ref):
    r, h = ref.upper().split(), hyp.upper().split()
    return levenshtein(h, r) / max(1, len(r))


def percentile(xs, q):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * q / 100
    f = int(k)
    return xs[f] + (xs[min(f + 1, len(xs) - 1)] - xs[f]) * (k - f)


def cluster_bootstrap(groups, reps=4000, seed=0, alpha=0.05):
    """95% CI for a pooled rate when trials are clustered (e.g. by sign). groups: list of (k, n)."""
    import random
    rng = random.Random(seed)
    if not groups:
        return float("nan"), float("nan")
    vals = []
    for _ in range(reps):
        pick = [groups[rng.randrange(len(groups))] for _ in groups]
        n = sum(g[1] for g in pick)
        vals.append(sum(g[0] for g in pick) / n if n else 0.0)
    vals.sort()
    return vals[int(reps * alpha / 2)], vals[int(reps * (1 - alpha / 2)) - 1]
