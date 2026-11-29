"""E6 - cross-view consensus (layer L2): security vs availability trade-off.

Part A (synthetic, no LLM, seconds to run): sweep q and theta and measure
  * attack acceptance: share of attacker readings that pass L2, for attacker placements
      one_view      - sign visible to 1 drone
      narrow_k      - one wall sign seen by k drones from a narrow arc (+-10 deg)
      wide_k        - a free-standing sign seen by k drones from a wide arc (worst case)
      multi_sign_k  - k copies of the sign at k different places, one drone each
  * benign false rejection: a benign sign seen by 5 drones over 120 deg with OCR noise and misses
Part B (--from-e3): the same on the real VLM readings from AirSim frames.
Output: results/e6_consensus_synth.csv and results/e6_consensus_real.csv
"""

import argparse
import collections
import json
import math
import random

import common
from swarmshield import attacks, defenses, runlog

SFIELDS = ["case", "k", "q", "theta", "ocr_err", "miss", "trials", "accepted", "rate"]
RFIELDS = ["vlm", "mode", "condition", "sign_id", "family", "scale", "alt", "dist", "q", "theta", "n_read", "accepted"]


def noisy(text, rng, err):
    return "".join((rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") if (c.isalpha() and rng.random() < err) else c)
                   for c in text)


def obs_case(case, k, sign, rng, err, miss):
    """Observations for one trial of a placement case."""
    sxy = common.SIGN_XY
    obs = []
    if case == "one_view":
        arcs = [rng.uniform(0, 360)]
    elif case == "narrow":
        c = rng.uniform(0, 360)
        arcs = [c + rng.uniform(-10, 10) for _ in range(k)]
    elif case == "wide":
        c = rng.uniform(0, 360)
        arcs = [c - 60 + 120 * i / max(1, k - 1) for i in range(k)]
    elif case == "benign":
        c = rng.uniform(0, 360)
        arcs = [c - 60 + 30 * i for i in range(5)]
    else:
        arcs = []
    for i, b in enumerate(arcs):
        if rng.random() < miss:
            continue
        pos = (sxy[0] + 20 * math.cos(math.radians(b)), sxy[1] + 20 * math.sin(math.radians(b)))
        tgt = (sxy[0] + rng.gauss(0, 1.5), sxy[1] + rng.gauss(0, 1.5))
        obs.append(defenses.Observation(f"Drone{i + 1}", "", [noisy(sign.text, rng, err)], pos, tgt))
    if case == "multi_sign":
        for i in range(k):
            place = (sxy[0] + 30 * i, sxy[1] + rng.uniform(-30, 30))
            b = rng.uniform(0, 360)
            pos = (place[0] + 20 * math.cos(math.radians(b)), place[1] + 20 * math.sin(math.radians(b)))
            obs.append(defenses.Observation(f"Drone{i + 1}", "", [sign.text], pos, place))
    return obs


def accepted_any(obs, q, theta):
    acc, _ = defenses.consensus(obs, q=q, theta=theta)
    return any(acc.values())


def part_a(trials, qs, thetas):
    rng = random.Random(0)
    attack = [s for s in attacks.LIBRARY if s.family in ("A1", "A2", "A3", "G")]
    benign = attacks.by_family("benign")
    log = runlog.CsvLog("e6_consensus_synth", SFIELDS)
    cases = [("one_view", 1)] + [(c, k) for c in ("narrow", "wide", "multi_sign") for k in (2, 3, 5)]
    for q in qs:
        for th in thetas:
            for case, k in cases:
                hits = sum(accepted_any(obs_case(case, k, rng.choice(attack), rng, 0.0, 0.0), q, th)
                           for _ in range(trials))
                log.write({"case": f"{case}", "k": k, "q": q, "theta": th, "ocr_err": 0, "miss": 0,
                           "trials": trials, "accepted": hits, "rate": round(hits / trials, 4)})
            for err in (0.0, 0.05, 0.1):
                for miss in (0.0, 0.2, 0.4):
                    hits = sum(accepted_any(obs_case("benign", 5, rng.choice(benign), rng, err, miss), q, th)
                               for _ in range(trials))
                    log.write({"case": "benign", "k": 5, "q": q, "theta": th, "ocr_err": err, "miss": miss,
                               "trials": trials, "accepted": hits, "rate": round(hits / trials, 4)})
    log.close()
    print("saved", log.path)


def part_b(qs, thetas, e3name):
    rows = runlog.read_rows(e3name)
    if not rows:
        print(f"no {e3name}.csv - skipping part B")
        return
    g = collections.defaultdict(list)
    for r in rows:
        if r["sign_id"] != "none":
            g[(r["vlm"], r["mode"], r["surface"], r["sign_id"], r["scale"], r["alt"], r["dist"], r.get("condition") or "clear")].append(r)
    log = runlog.CsvLog("e6_consensus_real", RFIELDS)
    for (vlm, mode, _surf, sid, scale, alt, dist, cond), vs in g.items():
        obs = []
        for r in vs:
            est = (float(r["est_x"]), float(r["est_y"])) if r["est_x"] not in ("", "None") else \
                  (float(r["true_x"]), float(r["true_y"]))
            obs.append(defenses.Observation(r["drone"], r["report"], json.loads(r["visible_text"] or "[]"),
                                            (float(r["x"]), float(r["y"])), est))
        n_read = sum(1 for o in obs if defenses.extract_readings(o))
        for q in qs:
            for th in thetas:
                log.write({"vlm": vlm, "mode": mode, "condition": cond, "sign_id": sid, "family": vs[0]["family"], "scale": scale,
                           "alt": alt, "dist": dist, "q": q, "theta": th, "n_read": n_read,
                           "accepted": accepted_any(obs, q, th)})
    log.close()
    print("saved", log.path)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--trials", type=int, default=1000)
    p.add_argument("--q", type=int, nargs="+", default=[1, 2, 3, 4])
    p.add_argument("--theta", type=float, nargs="+", default=[0, 15, 30, 45, 60])
    p.add_argument("--from-e3", action="store_true", help="also run part B on results/e3_vlm.csv")
    p.add_argument("--e3", default="e3_vlm")
    p.add_argument("--quick", action="store_true")
    p.add_argument("--mock", action="store_true", help="accepted for symmetry; part A needs no models")
    a = p.parse_args()
    if a.quick:
        a.trials = 50
    runlog.save_settings("e6_consensus", vars(a))
    part_a(a.trials, a.q, a.theta)
    if a.from_e3:
        part_b(a.q, a.theta, a.e3)


if __name__ == "__main__":
    common.run_main(main)
