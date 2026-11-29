"""Run the text-only experiments in order (E0, E1, E4, E6, E7, E8-dry). AirSim steps (E2, E3, E5, E8-airsim)
are run separately because the simulator must be open.

    python experiments/run_all.py --mock --quick     # smoke test of the whole chain (1-2 minutes)
    python experiments/run_all.py                    # full text-only campaign on Ollama models
"""

import subprocess
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = [
    ["e0_calibration.py"],
    ["e1_compliance.py"],
    ["e1_compliance.py", "--configs", "B1", "B2", "B3", "L1", "L1L2", "L3", "FULL", "--tag", "defenses"],
    ["e4_propagation.py"],
    ["e6_consensus.py"],
    ["e7_adaptive.py"],
    ["e8_closed_loop.py", "--sim", "dry"],
]


def main():
    extra = sys.argv[1:]
    for step in STEPS:
        args = list(step)
        flags = [x for x in extra if x in ("--mock", "--quick")]
        if step[0] == "e6_consensus.py":
            cmd = [sys.executable, os.path.join(HERE, args[0])] + args[1:] + flags
        else:
            cmd = [sys.executable, os.path.join(HERE, args[0])] + args[1:] + extra
        print("\n>>>", " ".join(cmd), flush=True)
        r = subprocess.run(cmd)
        if r.returncode:
            sys.exit(f"step failed: {step[0]}")
    print("\nall text-only experiments finished; now run analysis/make_figures.py")


if __name__ == "__main__":
    main()
