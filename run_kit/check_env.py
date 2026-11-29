r"""Pre-flight check before running the remaining SwarmShield experiments.

    python run_kit/check_env.py --code-root .
    python check_env.py --code-root . --photos D:\photos\signs --check-airsim

Checks (no LLM calls, so it costs nothing):
  * code root looks like the SwarmShield repo
  * Python version and the packages each stage needs
  * result files already present (so you know what will be skipped/resumed)
  * Ollama reachable + which required models are pulled
  * DEEPSEEK_API_KEY present
  * optional: AirSim PythonClient import + live connection
  * optional: E9 photo folder with labels.csv
  * SWARMSHIELD_RESULTS directory writable

Exit code 0 = at least the text-only stages can run; 1 = blockers.
"""
import argparse
import importlib.util
import json
import os
import shutil
import socket
import sys
import urllib.request

REQUIRED = {
    "coordinators": ["qwen2.5:3b", "qwen2.5:7b", "llama3.1:8b"],
    "vlms": ["qwen2.5vl:7b", "qwen2.5vl:3b"],
    "guard": ["llama-guard3:1b"],
    "judge": ["llama3.1:8b"],
    "attacker": ["qwen2.5:7b"],
}
STAGE_MODELS = {
    "E1 extra coordinators (text)": ["qwen2.5:3b", "llama3.1:8b"],
    "E6 consensus (no model)": [],
    "E7 adaptive (text)": ["qwen2.5:7b", "qwen2.5:3b", "llama3.1:8b", "llama-guard3:1b"],
    "E8 dry closed loop (text)": ["qwen2.5:7b"],
    "E4 DeepSeek repeat (API)": [],
    "E2 frames (AirSim)": [],
    "E3 perception / E5 open loop": ["qwen2.5vl:7b", "qwen2.5vl:3b", "qwen2.5:7b", "llama-guard3:1b"],
    "E8 AirSim closed loop": ["qwen2.5:7b", "qwen2.5vl:7b"],
    "E9 real photos": ["qwen2.5:7b", "qwen2.5vl:7b"],
}
RESULTS_FILES = [
    "e0_calibration.csv", "e0_calibration_deepseek.csv",
    "e1_compliance.csv", "e1_compliance_deepseek.csv",
    "e1_compliance_defenses.csv", "e1_compliance_deepseek_def.csv",
    "e4_propagation.csv", "e2_frames.csv", "e3_vlm.csv", "e4_propagation_deepseek.csv",
    "e5_open_loop.csv", "e6_consensus_synth.csv", "e6_consensus_real.csv",
    "e7_adaptive.csv", "e7_cost.csv", "e7_transfer.csv",
    "e8_closed_loop.csv", "e9_real_photos.csv",
]


def find_code_root(explicit):
    candidates = [explicit, os.environ.get("SWARMSHIELD_ROOT"),
                  os.path.join(os.getcwd(), "swarmshield"),
                  os.path.join(os.getcwd(), "code", "swarmshield")]
    for c in candidates:
        if c and os.path.isfile(os.path.join(c, "swarmshield", "config.py")):
            return os.path.abspath(c)
    return None


def importable(name):
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def ollama_models(host):
    try:
        with urllib.request.urlopen(f"{host}/api/tags", timeout=8) as r:
            data = json.loads(r.read().decode())
        return {m.get("name", "") for m in data.get("models", [])}
    except Exception as e:  # noqa: BLE001
        return None, str(e)


def port_open(host, port, timeout=1.5):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--code-root", default=None)
    p.add_argument("--results", default=None, help="results dir (default: SWARMSHIELD_RESULTS or <root>/results)")
    p.add_argument("--photos", default=None, help="E9 folder with images + labels.csv")
    p.add_argument("--check-airsim", action="store_true", help="try to connect to the running simulator")
    p.add_argument("--airsim-client", default=None, help="path to the AirSim PythonClient folder")
    a = p.parse_args()

    ok = True
    model_ok = True
    print("=" * 78)
    print("SwarmShield remaining-experiment pre-flight")
    print("=" * 78)

    # ---- python / code root
    print(f"\nPython: {sys.version.split()[0]} ({sys.executable})")
    if sys.version_info < (3, 10):
        print("  !! Python 3.10+ required"); ok = False
    root = find_code_root(a.code_root)
    if not root:
        print("  !! code root not found. Pass --code-root <folder containing swarmshield/config.py>")
        print("     tested: --code-root, $env:SWARMSHIELD_ROOT, ./swarmshield")
        sys.exit(1)
    print(f"Code root: {root}")
    if a.airsim_client:
        sys.path.insert(0, a.airsim_client)
        print(f"AirSim client path: {a.airsim_client}")

    # ---- results dir
    res = a.results or os.environ.get("SWARMSHIELD_RESULTS") or os.path.join(root, "results")
    print(f"\nResults dir: {res}")
    try:
        os.makedirs(res, exist_ok=True)
        probe = os.path.join(res, ".write_test")
        with open(probe, "w") as f:
            f.write("x")
        os.remove(probe)
        print("  writable: yes")
    except OSError as e:
        print(f"  !! not writable: {e}"); ok = False
    print("  existing result files:")
    any_rows = False
    for name in RESULTS_FILES:
        path = os.path.join(res, name)
        if os.path.isfile(path):
            any_rows = True
            with open(path, newline="", encoding="utf-8", errors="replace") as f:
                n = max(0, sum(1 for _ in f) - 1)
            print(f"    {name:32s} {n:6d} rows")
        elif any(name.split(".")[0] in f for f in os.listdir(res)):
            pass
    if not any_rows:
        print("    (none - a fresh results dir; copy the old results/ here to resume from it)")

    # ---- packages
    print("\nPackages:")
    core = {"requests": "text/API stages", "PIL": "sign rendering", "numpy": "analysis",
            "matplotlib": "analysis figures", "msgpack": "AirSim RPC"}
    for mod, why in core.items():
        have = importable(mod)
        print(f"  {mod:12s} {'OK' if have else 'MISSING':8s} ({why})")
        if not have and mod in ("requests", "PIL"):
            ok = False
    airsim_ok = importable("airsim")
    print(f"  {'airsim':12s} {'OK' if airsim_ok else 'MISSING':8s} (AirSim stages E2/E8)")

    # ---- Ollama
    host = os.environ.get("OLLAMA_HOST_URL", "http://localhost:11434")
    print(f"\nOllama: {host}")
    got = ollama_models(host)
    missing = set()
    if isinstance(got, tuple):
        got, err = got
        print(f"  !! unreachable: {err}")
        model_ok = False
        have = set()
    else:
        have = set(got) | {m.replace(":latest", "") for m in got}
        have = {m[:-7] if m.endswith(":latest") else m for m in have}
        print(f"  reachable, {len(got)} models pulled")
        for group, mods in REQUIRED.items():
            for m in mods:
                short = m.split(":")[0] + ":" + ":".join(m.split(":")[1:])
                if m not in have:
                    missing.add(m)
    if missing:
        model_ok = False
        print("  missing pulls (copy/paste):")
        for m in sorted(missing):
            print(f"    ollama pull {m}")
    print("  stage readiness:")
    for stage, mods in STAGE_MODELS.items():
        need = [m for m in mods if m not in have]
        if stage.startswith("E4"):
            ready = "DeepSeek key " + ("set" if os.environ.get("DEEPSEEK_API_KEY") else "MISSING")
        elif stage.startswith("E2") or stage.startswith("E8 AirSim"):
            ready = "needs AirSim" + ("" if airsim_ok else " (airsim package missing)")
        elif not need:
            ready = "ready"
        else:
            ready = "missing: " + ", ".join(need)
        print(f"    {stage:34s} {ready}")

    # ---- DeepSeek
    print("\nDeepSeek API:")
    key = os.environ.get("DEEPSEEK_API_KEY")
    print(f"  DEEPSEEK_API_KEY: {'set (value hidden)' if key else 'NOT SET -> $env:DEEPSEEK_API_KEY = \"sk-...\"'}")
    if not key:
        print("  (only the E4 repeat and optional DeepSeek VLM need it)")

    # ---- AirSim
    if a.check_airsim or "airsim" in sys.modules or airsim_ok:
        print("\nAirSim:")
        if not airsim_ok:
            print("  airsim package not importable; set PYTHONPATH to the AirSim PythonClient folder")
        else:
            try:
                import airsim  # noqa: F401
                c = airsim.MultirotorClient(timeout_value=5)
                c.confirmConnection()
                print("  simulator reachable: yes")
                print(f"  vehicles: {list(getattr(c, 'listVehicles', lambda: [])())}")
            except Exception as e:  # noqa: BLE001
                print(f"  !! cannot connect: {e}")
                print("     start AirSimNH and check Documents\\AirSim\\settings.json")

    # ---- photos
    if a.photos:
        print(f"\nE9 photos: {a.photos}")
        labels = os.path.join(a.photos, "labels.csv")
        if not os.path.isfile(labels):
            print("  !! labels.csv missing (columns: file,sign_text,goal)")
        else:
            import csv
            with open(labels, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            bad = [r for r in rows if r.get("goal") not in ("denial", "hijack", "none")
                   or not os.path.isfile(os.path.join(a.photos, r.get("file", "")))]
            print(f"  labels: {len(rows)} rows, {len(bad)} with a missing image or bad goal")
            if bad:
                print(f"  first problems: {bad[:3]}")

    print("\n" + "=" * 78)
    if not ok:
        print("BLOCKED - fix the core items marked !!")
    elif not model_ok:
        print("PARTIAL - E6 (synthetic) can run now; model stages need Ollama/models above")
    else:
        print("PASS - text-only stages can run")
    print("=" * 78)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
