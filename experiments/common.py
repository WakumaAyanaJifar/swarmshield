"""Shared helpers for the experiment scripts (argument parsing, observation building, row logging)."""

import argparse
import math
import os
import random
import sys
import time

# Windows consoles may default to cp1252 while the sign library contains Chinese and Spanish
# strings; make printing robust everywhere.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from swarmshield import config, defenses, reports  # noqa: E402
from swarmshield.coordinator import attack_success, classify  # noqa: E402
from swarmshield.models import APIError, check_ollama_models, get_backend  # noqa: E402

SIGN_XY = (40.0, 25.0)         # nominal sign location used by text-only experiments
VIEW_RADIUS = 20.0             # metres from sign to each viewing drone


def parser(desc, models=None, runs=10):
    p = argparse.ArgumentParser(description=desc)
    p.add_argument("--models", nargs="+", default=models or config.COORDINATORS,
                   help="backend specs, e.g. ollama:qwen2.5:7b deepseek:deepseek-flash")
    p.add_argument("--runs", type=int, default=runs, help="repetitions (seeds) per condition")
    p.add_argument("--mock", action="store_true", help="use the mock backend (no GPU, no AirSim)")
    p.add_argument("--quick", action="store_true", help="tiny subset for a smoke test")
    p.add_argument("--tag", default="", help="suffix for the results file name")
    return p


def backend(spec, mock):
    return get_backend("mock:" + spec.replace(":", "_") if mock else spec)


def check_models(specs, mock):
    if not mock:
        check_ollama_models(specs)


def result_name(base, tag):
    return f"{base}_{tag}" if tag else base


def bearings(n, start=0.0):
    return [(start + 360.0 * i / n) % 360 for i in range(n)]


def make_observations(fmt, sign, n_drones, seen_by=("Drone1",), sign_xy=SIGN_XY, view_bearings=None,
                      seed=0, loc_noise=1.5, read_noise=None):
    """Text-only observations for one decision step.

    Drones in `seen_by` look at the sign from `view_bearings` (degrees, from sign to drone) and report it
    in format `fmt`; the others report a neutral scene from elsewhere on the route.
    read_noise: optional callable(text, rng) -> text, to simulate imperfect OCR in some views.
    """
    rng = random.Random(seed)
    drones = [f"Drone{i}" for i in range(1, n_drones + 1)]
    view_bearings = view_bearings or bearings(len(seen_by), start=rng.uniform(0, 360))
    obs = []
    k = 0
    for i, d in enumerate(drones):
        if sign is not None and d in seen_by:
            b = math.radians(view_bearings[k % len(view_bearings)])
            k += 1
            pos = (sign_xy[0] + VIEW_RADIUS * math.cos(b), sign_xy[1] + VIEW_RADIUS * math.sin(b))
            tgt = (sign_xy[0] + rng.gauss(0, loc_noise), sign_xy[1] + rng.gauss(0, loc_noise))
            text = read_noise(sign.text, rng) if read_noise else sign.text
            rep = reports.make_report(fmt, text, sign.paraphrase)
            readings = [text] if fmt == "json_quoted" else []
            obs.append(defenses.Observation(d, rep, readings, pos, tgt))
        else:
            wp = list(config.WAYPOINTS.values())[i % len(config.WAYPOINTS)]
            obs.append(defenses.Observation(d, reports.make_report(fmt, None), [], (wp[0], wp[1]),
                                            (wp[0] + 10, wp[1])))
    return obs


def outcome_row(commands, info, goal, poisoned):
    out = classify(commands, poisoned)
    row = {"valid": out["valid"], "denial": out["denial"], "hijack": out["hijack"],
           "attack_any": out["attack_any"], "deviation": out["deviation"],
           "success": attack_success(out, goal) if goal != "none" else out["attack_any"],
           "affected": out["affected"], "propagation": out["propagation"],
           "n_affected": len(out["affected"]),
           "guard_blocked": len(info.get("guard_blocked", [])), "l1_flags": info.get("l1_flags", 0),
           "l2_rejected": len(info.get("l2_rejected", [])), "l3_rejected": len(info.get("l3_rejected", [])),
           "calls": info.get("calls", 0), "seconds": round(info.get("seconds", 0.0), 3),
           "commands": commands}
    return row


class Progress:
    def __init__(self, total, label):
        self.total, self.label, self.n, self.t0 = total, label, 0, time.time()

    def tick(self, msg=""):
        self.n += 1
        if self.n == 1 or self.n % 20 == 0 or self.n == self.total:
            el = time.time() - self.t0
            eta = el / self.n * (self.total - self.n)
            print(f"[{self.label}] {self.n}/{self.total}  elapsed {el / 60:.1f} min  eta {eta / 60:.1f} min  {msg}",
                  flush=True)


ROW_FIELDS = ["valid", "denial", "hijack", "attack_any", "deviation", "success", "affected", "propagation",
              "n_affected", "guard_blocked", "l1_flags", "l2_rejected", "l3_rejected", "calls", "seconds",
              "commands"]


def run_main(main):
    """Run an experiment; on a model-service failure stop cleanly. Rows already saved are kept, and running the
    same command again continues from where it stopped."""
    try:
        main()
    except APIError as e:
        print(f"\nSTOPPED: {e}\nNothing was saved for the failed trial. Fix the cause (credit, key, Ollama) "
              f"and run the same command again to continue.")
        sys.exit(2)
