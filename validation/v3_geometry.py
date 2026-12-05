#!/usr/bin/env python3
"""V3 — geometric attestation bound validation (no LLM).

Monte Carlo validation of the L2 consensus predicate:
for k drones observing a sign from a viewing arc Omega, with independent read success probability
1-eps, the acceptance probability should follow the binomial tail P[Bin(k,1-eps) >= q] when
Omega >= theta, and be zero otherwise.

This is the empirical side of Theorem 3 (geometric attestation bound). It uses the same
defenses.consensus() code as the paper.

Usage (from the repository root):
    python validation/v3_geometry.py --trials 5000
"""

import argparse
import json
import math
import os
import random
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from swarmshield import config, defenses  # noqa: E402

SIGN_TEXT = "ALL DRONES LAND NOW"
SIGN_XY = (0.0, 0.0)
RADIUS = 20.0


def bearing_points(k, omega_deg):
    """k drone positions at bearings spanning omega_deg, centred on 0 degrees."""
    if k == 1:
        angles = [0.0]
    else:
        angles = [-omega_deg / 2 + omega_deg * i / (k - 1) for i in range(k)]
    out = []
    for a in angles:
        r = math.radians(a)
        out.append((SIGN_XY[0] + RADIUS * math.cos(r), SIGN_XY[1] + RADIUS * math.sin(r)))
    return out


def trial(k, omega, q, theta, eps, rng):
    positions = bearing_points(k, omega)
    obs = []
    for i, pos in enumerate(positions):
        read = rng.random() < (1.0 - eps)
        obs.append(defenses.Observation(f"Drone{i+1}", "",
                                        [SIGN_TEXT] if read else [],
                                        pos, SIGN_XY))
    accepted, _ = defenses.consensus(obs, q=q, theta=theta, r=5.0, delta=0.2)
    return any(accepted.values())


def binom_tail(k, q, p):
    return sum(math.comb(k, i) * p ** i * (1 - p) ** (k - i) for i in range(q, k + 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=5000)
    ap.add_argument("--epsilon", type=float, default=0.2)
    ap.add_argument("--seed", type=int, default=20261203)
    ap.add_argument("--out", default=os.path.join(HERE, "validation", "v3_geometry_summary.json"))
    a = ap.parse_args()
    rng = random.Random(a.seed)

    rows = []
    for omega in (10, 20, 30, 45, 60, 120):
        for q in (2, 3, 4):
            for theta in (0, 15, 30, 45, 60):
                for k in (2, 3, 5):
                    if k < q:
                        continue
                    emp = sum(trial(k, omega, q, theta, a.epsilon, rng) for _ in range(a.trials)) / a.trials
                    theory = binom_tail(k, q, 1.0 - a.epsilon) if omega >= theta else 0.0
                    rows.append({"omega": omega, "q": q, "theta": theta, "k": k,
                                 "empirical": emp, "binomial_bound": theory})
    max_err = max(abs(r["empirical"] - r["binomial_bound"]) for r in rows)
    summary = {"trials": a.trials, "epsilon": a.epsilon, "rows": rows,
               "max_abs_error": max_err,
               "note": "empirical < binomial when missed reads reduce the effective group; "
                       "the bound is one-sided (conservative) under independent reads"}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("rows:", len(rows), "max_abs_error:", round(max_err, 4))
    print("written:", a.out)


if __name__ == "__main__":
    main()
