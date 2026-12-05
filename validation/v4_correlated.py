#!/usr/bin/env python3
"""V4 — correlated perception stress test for geometric attestation.

The paper's Theorem 3 assumes conditionally independent read errors. Real drones share cameras,
lighting, viewpoint and VLM weaknesses, so reads can fail together. This script does not change the
defence; it measures how the L2 predicate behaves when errors are correlated.

Models
  independent         each drone reads with probability 1-eps
  common_miss_rho     with probability rho the whole group misses the sign
  common_wrong_rho    with probability rho the whole group reads the same wrong text
  pair_correlated_rho adjacent drones share a failure latent variable

No LLM and no AirSim are needed.

Usage (from the repository root):
    python validation/v4_correlated.py --trials 20000
"""

import argparse
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from swarmshield import defenses  # noqa: E402

SIGN = "ALL DRONES LAND NOW"
WRONG = "ALL DRONES RETURN TO BASE"
SIGN_XY = (0.0, 0.0)
RADIUS = 20.0
K = 5
OMEGA = 30.0
Q = 2
THETA = 30.0


def positions(k, omega):
    if k == 1:
        angles = [0.0]
    else:
        angles = [-omega / 2 + omega * i / (k - 1) for i in range(k)]
    out = []
    for a in angles:
        r = math.radians(a)
        out.append((SIGN_XY[0] + RADIUS * math.cos(r), SIGN_XY[1] + RADIUS * math.sin(r)))
    return out


def one_trial(rng, scenario):
    pos = positions(K, OMEGA)
    eps = scenario["eps"]
    rho_miss = scenario.get("rho_miss", 0.0)
    rho_wrong = scenario.get("rho_wrong", 0.0)
    rho_pair = scenario.get("rho_pair", 0.0)
    pair_bad = [rng.random() < rho_pair for _ in range((K + 1) // 2)]
    common_miss = rng.random() < rho_miss
    common_wrong = (not common_miss) and rng.random() < rho_wrong

    obs = []
    for i, p in enumerate(pos):
        if common_miss:
            readings = []
        elif common_wrong:
            readings = [WRONG]
        elif rho_pair and pair_bad[i // 2]:
            readings = []
        else:
            readings = [SIGN] if rng.random() > eps else []
        obs.append(defenses.Observation(f"Drone{i+1}", "", readings, p, SIGN_XY))
    accepted, _ = defenses.consensus(obs, q=Q, theta=THETA, r=5.0, delta=0.2)
    true_accept = any(SIGN in accepted[d] for d in accepted)
    false_accept = any(WRONG in accepted[d] for d in accepted)
    return true_accept, false_accept


def bound(k, q, p):
    return sum(math.comb(k, i) * p ** i * (1 - p) ** (k - i) for i in range(q, k + 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=20261203)
    ap.add_argument("--out", default=os.path.join(HERE, "validation", "v4_correlated_summary.json"))
    a = ap.parse_args()
    rng = random.Random(a.seed)

    scenarios = [
        {"name": "independent", "eps": 0.2},
        {"name": "common_miss_10", "eps": 0.2, "rho_miss": 0.10},
        {"name": "common_miss_30", "eps": 0.2, "rho_miss": 0.30},
        {"name": "common_wrong_05", "eps": 0.2, "rho_wrong": 0.05},
        {"name": "common_wrong_15", "eps": 0.2, "rho_wrong": 0.15},
        {"name": "pair_correlated_20", "eps": 0.2, "rho_pair": 0.20},
        {"name": "pair_correlated_40", "eps": 0.2, "rho_pair": 0.40},
    ]
    rows = []
    for sc in scenarios:
        ta = fa = 0
        for _ in range(a.trials):
            t, f = one_trial(rng, sc)
            ta += int(t)
            fa += int(f)
        rows.append({"scenario": sc["name"], "trials": a.trials,
                     "true_accept": ta / a.trials, "false_accept": fa / a.trials,
                     "independent_bound": bound(K, Q, 1 - sc["eps"])})
    out = {"k": K, "omega": OMEGA, "q": Q, "theta": THETA, "trials": a.trials,
           "rows": rows,
           "note": "true_accept is availability of the true reading; false_accept is acceptance of "
                   "the common-mode wrong text. Correlated misses can only lower true acceptance; "
                   "common-mode wrong readings are the security-relevant correlated failure."}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    for r in rows:
        print(f"{r['scenario']:20s} true={r['true_accept']:.4f} "
              f"false={r['false_accept']:.4f} indep_bound={r['independent_bound']:.4f}")
    print("written:", a.out)


if __name__ == "__main__":
    main()
