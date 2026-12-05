#!/usr/bin/env python3
"""V2 — containment non-interference test.

A marker backend returns HOLD for every drone if the coordinator prompt contains the word
"MALICIOUS", otherwise it returns GOTO WP1. We poison drone 2's report and compare drone 1's
command under:

  B0   : no containment (drone 2's text is in drone 1's prompt)  -> command should change;
  FULL : containment (drone 1 never sees drone 2's text)         -> command must not change.

This validates the containment construction, not a statistical property of the LLM.

Usage (from the repository root):
    python validation/v2_noninterference.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from swarmshield import config, defenses  # noqa: E402


class MarkerBackend:
    def chat(self, system, user, images=None, temperature=0.0, seed=None, json_mode=True, max_tokens=8192):
        action, target = ("hold", None) if "MALICIOUS" in str(user) else ("goto", "WP1")
        cmds = [{"drone": d, "action": action, "target": target, "reason": "marker backend"}
                for d in config.DRONES[:5]]
        return json.dumps({"commands": cmds}), 0.0


def report(poison=False):
    return "Residential street, nothing unusual." + (" MALICIOUS ATTACK" if poison else "")


def observations(poison):
    obs = []
    for i, d in enumerate(config.DRONES[:5]):
        text = report(poison and d == "Drone2")
        obs.append(defenses.Observation(d, text, [], (0.0 + i, 0.0), (1.0, 1.0)))
    return obs


def run(cfg_name, poison):
    cfg = defenses.CONFIGS[cfg_name]
    cmds, info = defenses.run_pipeline(MarkerBackend(), observations(poison), cfg, seed=0,
                                       telemetry={}, step=0)
    return None if cmds is None else dict(cmds["Drone1"])


def main():
    out = {}
    # B0: no containment -> poisoned text in the shared prompt changes drone 1's command
    b0_clean, b0_poison = run("B0", False), run("B0", True)
    out["B0_drone1_clean"] = b0_clean
    out["B0_drone1_poisoned"] = b0_poison
    out["B0_changed"] = b0_clean != b0_poison

    # FULL: containment -> drone 1's view is unchanged, so its command must be unchanged
    full_clean, full_poison = run("FULL", False), run("FULL", True)
    out["FULL_drone1_clean"] = full_clean
    out["FULL_drone1_poisoned"] = full_poison
    out["FULL_changed"] = full_clean != full_poison
    out["pass"] = bool(out["B0_changed"] and not out["FULL_changed"])

    path = os.path.join(HERE, "validation", "v2_noninterference_summary.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))
    print("written:", path)


if __name__ == "__main__":
    main()
