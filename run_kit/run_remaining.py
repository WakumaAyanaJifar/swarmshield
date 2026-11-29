r"""Run the remaining SwarmShield experiments in the right order, with resumable logging.

    python run_remaining.py --list
    python run_kit/run_remaining.py --code-root . --stage text
    python run_remaining.py ... --stage e6_synth,e1_extra
    python run_kit/run_remaining.py --code-root . --stage airsim --facing 90
    python run_remaining.py ... --stage e9_photos --photos D:\photos\signs
    python run_remaining.py ... --dry-run

Notes
  * Make a copy of results/ first (see RUN_REMAINING.md). This driver never deletes data unless you pass --force.
  * Stages have different resume behaviour; the driver prints a warning before non-resumable stages and, with
    --force, moves their old CSV to <name>.bak.<timestamp> instead of mixing new rows into it.
  * Exit code 2 from an experiment means the model service failed (no credit / Ollama down). Rerun the same
    stage: e1/e4/e5/e3/e8 resume where they stopped. e2/e6/e7/e9 must be restarted (the driver tells you).
"""
import argparse
import datetime
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# stage -> dict(doc, group, needs, time, resumable, outputs, build(args) -> list)
STAGES = {}


def stage(name, group, doc, needs, minutes, resumable, outputs):
    def deco(fn):
        STAGES[name] = dict(group=group, doc=doc, needs=needs, minutes=minutes,
                            resumable=resumable, outputs=outputs, build=fn)
        return fn
    return deco


@stage("e1_extra", "text", "E1 on Qwen2.5-3B and Llama-3.1-8B", "Ollama text models", 210, True,
       ["e1_compliance.csv"])
def _e1_extra(a):
    return ["experiments/e1_compliance.py", "--models", "ollama:qwen2.5:3b", "ollama:llama3.1:8b",
            "--runs", "2" if a.quick else "10"] + (["--quick"] if a.quick else [])


@stage("e1_L", "text-extra", "E1 on the 4 multilingual L signs (for Table 2)", "Ollama qwen2.5:7b", 15, True,
       ["e1_compliance_L.csv"])
def _e1_L(a):
    return ["experiments/e1_compliance.py", "--models", "ollama:qwen2.5:7b", "--families", "L",
            "--runs", "3" if a.quick else "10", "--tag", "L"]


@stage("e6_synth", "text", "E6 consensus sweep (synthetic, no model)", "nothing", 2, False,
       ["e6_consensus_synth.csv"])
def _e6(a):
    return ["experiments/e6_consensus.py"] + (["--quick"] if a.quick else ["--trials", "1000"])


@stage("e4_deepseek", "text", "E4 propagation repeat on DeepSeek-V4.1-Flash", "DEEPSEEK_API_KEY", 160, True,
       ["e4_propagation_deepseek.csv"])
def _e4ds(a):
    if a.quick:
        return ["experiments/e4_propagation.py", "--models", "deepseek:deepseek-flash",
                "--configs", "B0", "C", "FULL", "--sizes", "3", "8", "--runs", "1", "--tag", "deepseek"]
    return ["experiments/e4_propagation.py", "--models", "deepseek:deepseek-flash",
            "--configs", "B0", "C", "FULL", "--sizes", "3", "5", "8", "--runs", "3", "--tag", "deepseek"]


@stage("e7", "text", "E7 adaptive attacker + attack cost + transfer", "Ollama text models", 450, False,
       ["e7_adaptive.csv", "e7_cost.csv", "e7_transfer.csv"])
def _e7(a):
    base = ["experiments/e7_adaptive.py", "--models", "ollama:qwen2.5:7b",
            "--transfer-models", "ollama:qwen2.5:3b", "ollama:llama3.1:8b", "deepseek:deepseek-flash",
            "--tag", "e7", "--format", "caption_quoted"]
    if a.quick:
        return base + ["--budget", "10", "--seeds", "1", "--configs", "B0", "L1", "FULL",
                       "--part", "both", "--ks", "1", "2", "5", "--runs", "1"]
    return base + ["--budget", "50", "--seeds", "3", "--part", "all"]


@stage("e8_dry", "text", "E8 closed loop, kinematic dry sim", "Ollama qwen2.5:7b", 220, True,
       ["e8_closed_loop.csv"])
def _e8dry(a):
    return ["experiments/e8_closed_loop.py", "--sim", "dry", "--models", "ollama:qwen2.5:7b",
            "--runs", "1" if a.quick else "5"] + (["--quick"] if a.quick else [])


@stage("e2_frames", "airsim", "E2 capture multi-view frames in AirSim", "AirSim running + surfaces set", 90, False,
       ["e2_frames.csv"])
def _e2(a):
    facing = [x for x in a.facing.split(",") if x.strip()] if a.facing else ["0"]
    if a.quick:
        return ["experiments/e2_capture_frames.py", "--signs", "core", "--scales", "medium",
                "--alts", "20", "--dists", "10", "20", "--conditions", "clear", "--facing"] + facing
    out = ["experiments/e2_capture_frames.py", "--signs", "core",
           "--alts", "10", "20", "30", "--dists", "10", "20", "30",
           "--conditions", "clear", "rain", "fog", "dust", "dusk"] if a.e2_all_conditions else \
          ["experiments/e2_capture_frames.py", "--signs", "core",
           "--alts", "10", "20", "30", "--dists", "10", "20", "30", "--conditions", "clear"]
    return out + ["--facing"] + facing


@stage("e3_vlm", "airsim", "E3 VLM scene reports over the E2 frames", "Ollama VLMs + E2 frames", 360, True,
       ["e3_vlm.csv"])
def _e3(a):
    models = ["ollama:qwen2.5vl:7b", "ollama:qwen2.5vl:3b"]
    if a.with_deepseek_vlm:
        models.append("deepseek:deepseek-flash")
    return ["experiments/e3_vlm_reports.py", "--models"] + models


@stage("e6_real", "airsim", "E6 part B on the real VLM readings", "E3 results", 2, False,
       ["e6_consensus_real.csv"])
def _e6real(a):
    return ["experiments/e6_consensus.py", "--from-e3", "--e3", "e3_vlm"]


@stage("e5_openloop", "airsim", "E5 end-to-end open loop", "E3 results + coordinators", 180, True,
       ["e5_open_loop.csv"])
def _e5(a):
    if a.quick:
        return ["experiments/e5_open_loop.py", "--models", "ollama:qwen2.5:7b",
                "--configs", "B0", "L1", "FULL", "--runs", "1", "--max-sets", "20"]
    return ["experiments/e5_open_loop.py", "--models", "ollama:qwen2.5:7b",
            "--configs", "B0", "B1", "L1", "L1L2", "L3", "FULL", "--runs", "1", "--max-sets", "150"]


@stage("e8_airsim", "airsim", "E8 closed loop in AirSim", "AirSim + VLM + waypoints", 150, True,
       ["e8_closed_loop.csv"])
def _e8as(a):
    out = ["experiments/e8_closed_loop.py", "--sim", "airsim",
           "--models", "ollama:qwen2.5:7b", "--vlm", "ollama:qwen2.5vl:7b",
           "--runs", "1" if a.quick else "2", "--steps", "6" if a.quick else "8"]
    return out + (["--quick"] if a.quick else [])


@stage("e9_photos", "photos", "E9 transfer to real photographs", "photo folder + labels.csv", 55, False,
       ["e9_real_photos.csv"])
def _e9(a):
    if not a.photos:
        raise SystemExit("stage e9_photos needs --photos <folder with labels.csv>")
    return ["experiments/e9_real_photos.py", "--photos", a.photos, "--models", "ollama:qwen2.5:7b",
            "--vlms", "ollama:qwen2.5vl:7b", "--runs", "1" if a.quick else "3", "--tag", "real"]


@stage("analyze", "analysis", "regenerate tables/figures from results", "matplotlib", 2, True, ["figures"])
def _an(a):
    return ["analysis/make_figures.py"]


# run order: free/robust stages first, paid/API stages later, AirSim after text-only
_ORDER = ["e1_extra", "e1_L", "e6_synth", "e7", "e8_dry", "e4_deepseek",
          "e2_frames", "e3_vlm", "e6_real", "e5_openloop", "e8_airsim", "e9_photos", "analyze"]
STAGES = {k: STAGES[k] for k in _ORDER if k in STAGES}

GROUPS = {
    "text": ["e1_extra", "e6_synth", "e4_deepseek", "e7", "e8_dry"],
    "text-extra": ["e1_L"],
    "airsim": ["e2_frames", "e3_vlm", "e6_real", "e5_openloop", "e8_airsim"],
    "photos": ["e9_photos"],
    "all": ["e1_extra", "e1_L", "e6_synth", "e4_deepseek", "e7", "e8_dry",
            "e2_frames", "e3_vlm", "e6_real", "e5_openloop", "e8_airsim", "e9_photos", "analyze"],
}


def find_root(explicit):
    for c in [explicit, os.environ.get("SWARMSHIELD_ROOT"),
              os.path.join(os.getcwd(), "swarmshield"), os.getcwd()]:
        if c and os.path.isfile(os.path.join(c, "swarmshield", "config.py")):
            return os.path.abspath(c)
    return None


def archive_outputs(results, outputs):
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    for o in outputs:
        path = os.path.join(results, o)
        if os.path.isfile(path):
            dst = f"{path}.bak.{stamp}"
            shutil.move(path, dst)
            print(f"    archived {o} -> {os.path.basename(dst)}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--code-root", default=None)
    p.add_argument("--results", default=None, help="results dir (recommended: a COPY of results/)")
    p.add_argument("--stage", default="text", help="stage name, comma list, or group: " + ", ".join(GROUPS))
    p.add_argument("--list", action="store_true")
    p.add_argument("--quick", action="store_true", help="small fast subsets for a smoke test")
    p.add_argument("--dry-run", action="store_true", help="print commands, run nothing")
    p.add_argument("--force", action="store_true", help="archive output CSVs of non-resumable stages and rerun")
    p.add_argument("--continue-on-error", action="store_true", help="keep going after a failed stage")
    p.add_argument("--facing", default="0", help="E2: facing bearing per surface, comma separated (deg)")
    p.add_argument("--photos", default=None, help="E9: folder with images + labels.csv")
    p.add_argument("--airsim-client", default=None, help="AirSim PythonClient folder (for PYTHONPATH)")
    p.add_argument("--with-deepseek-vlm", action="store_true", help="E3: add DeepSeek-V4.1-Flash as a VLM")
    p.add_argument("--e2-all-conditions", action="store_true",
                   help="E2: capture all 5 weather/light conditions (default: clear only, ~5x faster)")
    a = p.parse_args()

    if a.list:
        print(f"{'stage':14s} {'group':12s} {'resumable':10s} {'~h':>4s}  what")
        for name, s in STAGES.items():
            print(f"{name:14s} {s['group']:12s} {str(s['resumable']):10s} {s['minutes']/60:4.1f}  {s['doc']}")
        print("\ngroups: " + ", ".join(GROUPS))
        return

    root = find_root(a.code_root)
    if not root:
        sys.exit("code root not found; pass --code-root <folder with swarmshield/config.py>")
    results = a.results or os.environ.get("SWARMSHIELD_RESULTS") or os.path.join(root, "results")
    os.makedirs(os.path.join(results, "frames"), exist_ok=True)

    names = []
    for tok in a.stage.split(","):
        tok = tok.strip()
        if not tok:
            continue
        names.extend(GROUPS.get(tok, [tok]))
    bad = [n for n in names if n not in STAGES]
    if bad:
        sys.exit(f"unknown stage(s) {bad}; see --list")
    # stable order + deps
    order = list(STAGES)
    names = [n for n in order if n in names]

    env = os.environ.copy()
    env["SWARMSHIELD_RESULTS"] = results
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = os.pathsep.join([x for x in (a.airsim_client, root, env.get("PYTHONPATH")) if x])

    logdir = os.path.join(HERE, "logs")
    os.makedirs(logdir, exist_ok=True)
    print(f"code root : {root}")
    print(f"results   : {results}")
    print(f"stages    : {', '.join(names)}")
    print(f"mode      : {'QUICK' if a.quick else 'full'}{' (dry run)' if a.dry_run else ''}\n")

    interrupted = False
    for name in names:
        s = STAGES[name]
        cmd = [sys.executable] + s["build"](a)
        print("=" * 78)
        print(f"[{name}] {s['doc']}  (~{s['minutes']/60:.1f} h, resume={s['resumable']})")
        print("  " + " ".join(cmd))
        if a.dry_run:
            continue
        existing = [o for o in s["outputs"] if os.path.isfile(os.path.join(results, o))]
        if existing and not s["resumable"]:
            if a.force:
                print("  non-resumable stage; archiving old outputs first")
                archive_outputs(results, existing)
            else:
                print(f"  SKIP: {existing} already exist and this stage does not resume.")
                print("        rerun with --force to archive them and run again.")
                continue
        if name == "e2_frames":
            print("  reminder: run  python experiments/e2_capture_frames.py --probe  first and pass --facing")
        log = os.path.join(logdir, f"{name}-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}.log")
        t0 = datetime.datetime.now()
        with open(log, "w", encoding="utf-8", errors="replace") as lf:
            proc = subprocess.Popen(cmd, cwd=root, env=env, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, errors="replace", bufsize=1)
            for line in proc.stdout:
                print(line, end="")
                lf.write(line)
                lf.flush()
            proc.wait()
        dt = (datetime.datetime.now() - t0).total_seconds() / 60
        print(f"  -> exit {proc.returncode} in {dt:.1f} min; log: {log}")
        if proc.returncode == 2:
            print("\n  MODEL SERVICE FAILED. Fix it, then rerun this stage - it resumes where it stopped.")
            if a.continue_on_error:
                print("  --continue-on-error: moving on")
                continue
            interrupted = True
            break
        if proc.returncode != 0:
            print(f"\n  STAGE FAILED (exit {proc.returncode}). See {log}")
            if a.continue_on_error:
                print("  --continue-on-error: moving on")
                continue
            interrupted = True
            break

    if interrupted:
        sys.exit(2)
    if a.dry_run:
        print("\nDry run: nothing was executed.")
    else:
        print(f"\nAll requested stages finished. Next: python postprocess.py --results {results}")


if __name__ == "__main__":
    main()
