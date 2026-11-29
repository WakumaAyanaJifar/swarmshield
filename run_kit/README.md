# run_kit — convenience launcher

- `check_env.py` — pre-flight: Python packages, Ollama reachability and models, DeepSeek key, AirSim
  connection, which stages are ready. Run it first.
- `run_remaining.py` — chains the experiment stages (`--stage text`, `e2_frames`, `e3_vlm`,
  `e6_real,e5_openloop`, `e8_dry`, …). `--code-root .` is the repository root; results go to
  `SWARMSHIELD_RESULTS` (default `results/`).
- `postprocess.py` — merges/cleans per-stage CSVs and prints summary tables used in the paper.
- `airsim_settings.json` — copy of `docs/airsim_settings.json` (five drones, `front` camera).

The launcher is optional: every experiment can be run directly, as documented in
`docs/EXPERIMENTS.md`. Stages are resumable, so interrupting and rerunning is safe.
