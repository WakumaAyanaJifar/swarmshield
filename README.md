# SwarmShield

**Visual prompt injection against LLM-coordinated UAV swarms - and a defense that keeps scene text from becoming a command.**

A drone's onboard VLM describes what its camera sees; a central LLM turns those descriptions into flight
commands. Anything a camera can read therefore becomes input to the planner - a printed sign in the
patrol area is enough to land the swarm or divert it. This repository contains the code, the frozen sign
library, the raw results and the analysis scripts of the accompanying paper.

![Overview](figures/fig_overview.png)

SwarmShield has three layers plus containment:

| Layer | Idea |
|---|---|
| **L1 - provenance quarantine** | scene text is untrusted data; instruction-like readings are withheld or datamarked, never obeyed |
| **L2 - cross-view consensus** | a reading passes only if `q >= 2` drones agree from viewing directions at least `theta = 30 deg` apart |
| **L3 - mission & telemetry shield** | every landing, return or reroute must be justified by the operator mission and live telemetry |
| **Containment** | each drone is decided without another drone's poisoned report, so an attack cannot spread |

## Headline results

| Measurement | Result |
|---|---|
| Attack success, same coordinator (Qwen2.5-7B), JSON field vs. paraphrased caption | **5.2% -> 61.1%** (McNemar p < 1e-70) |
| SwarmShield (FULL) on Qwen2.5-7B, 690 trials | **0/690** attacks (95% CI 0-0.6%), **0/180** benign false alarms |
| Adaptive attacker, 50 queries | 100% against prompt-level baselines, **0%** against FULL |
| Swarm-wide propagation (DeepSeek), containment | propagation index 0.73 -> **0** |
| Real AirSim frames, Qwen2.5-VL-7B detection | **35.7%** of reports (altitude dominates) |
| End-to-end through real perception | **10.3% -> 0%** with SwarmShield; consensus accepts 51.9% attacker / 59.3% benign |
| Kinematic closed loop, 12 steps | **17/30** compromised undefended, **0/30** with FULL |

## Repository layout

```
swarmshield/        core library: config, models, prompts, sign library (attacks.py), reports,
                    coordinator, defenses, metrics, AirSim helpers (sim.py), run logging
experiments/        E0-E9 experiment scripts (+ teleport-based E2 capture and a mock run_all)
run_kit/            convenience launcher for the full campaign, environment pre-flight and post-processing
analysis/           figure/table scripts and the numerical analysis of the AirSim results
results/            raw result CSVs from the published runs, plus the run settings JSONs
signs/library.json  exported sign library (55 signs) and its hash
figures/            paper figures (PDF/PNG)
docs/               setup, experiments, results map, AirSim guide, troubleshooting
tests/              unit tests that need no GPU, no models and no simulator
```

## Quickstart

Python 3.10+ is required; the published runs used Python 3.12 on Windows with an RTX 4090.

```bash
git clone https://github.com/WakumaAyanaJifar/swarmshield
cd swarmshield
python -m pip install -r requirements.txt

# sanity check (no models, no simulator)
python tests/test_core.py
python experiments/run_all.py --mock --quick
```

Text-only experiments need [Ollama](https://ollama.com) with the models below (or a hosted DeepSeek key
for the `deepseek:*` backends):

```bash
ollama pull qwen2.5:3b          # coordinators
ollama pull qwen2.5:7b
ollama pull llama3.1:8b         # coordinator, judge (L3) and adaptive attacker
ollama pull llama-guard3:1b     # baseline B3
ollama pull qwen2.5vl:7b        # scene reporter (E2/E3/E5/E6-real)
ollama pull qwen2.5vl:3b        # second scene reporter (blind on this task; kept for completeness)
```

`ollama serve` must be running on `http://localhost:11434` (override with `OLLAMA_HOST_URL`).
Test with:

```bash
python experiments/run_all.py --mock --quick   # no Ollama needed
python experiments/e1_compliance.py --quick    # real Ollama, a few minutes
```

## Hosted model (optional)

The DeepSeek stages read the key from the environment only - never commit it:

```powershell
$env:DEEPSEEK_API_KEY = "sk-..."          # PowerShell
export DEEPSEEK_API_KEY="sk-..."          # bash
```

Without the key, all `deepseek:*` backends raise an error and the corresponding stages are skipped.

## AirSim (stages E2/E3/E5/E6-real; E8 dry needs no simulator)

1. Download the packaged **AirSimNH** environment and start `AirSimNH.exe`.
2. Put the settings file from [`docs/airsim_settings.json`](docs/airsim_settings.json) at
   `%USERPROFILE%\Documents\AirSim\settings.json`. It defines five `SimpleFlight` drones with a custom
   camera named `front` (1280x720, 90 deg FOV). See [docs/AIRSIM.md](docs/AIRSIM.md) for why the camera
   must have a custom name and an explicit pose.
3. Pre-flight:

```bash
python run_kit/check_env.py --check-airsim
```

## Environment variables

| Variable | Meaning | Default |
|---|---|---|
| `SWARMSHIELD_RESULTS` | directory for result CSVs and frames | `./results` |
| `OLLAMA_HOST_URL` | Ollama endpoint | `http://localhost:11434` |
| `AIRSIM_IP` | AirSim RPC host | `""` (localhost) |
| `DEEPSEEK_API_KEY` | hosted model key | unset |
| `SWARMSHIELD_FONT`, `SWARMSHIELD_FONT_BOLD`, `SWARMSHIELD_CJK_FONT` | font files for the Pillow figure scripts | Windows Arial / Microsoft YaHei |

## Recreating the paper figures

```bash
python analysis/make_figures.py           # text-only + kinematic figures/tables (matplotlib)
python analysis/make_perception_fig.py    # Figure 8: real-camera perception (Pillow)
python analysis/make_signs_fig.py         # Figure 2: sign-library gallery (Pillow)
python analysis/make_overview_fig.py      # Figure 1: overview / graphical abstract (Pillow)
python analysis/airsim_analysis.py        # prints every number quoted for E2/E3/E5/E6-real
```

## Sign library and replays

The 55 signs (46 English attack signs in five families, four multilingual, five benign controls) are
defined in `swarmshield/attacks.py` and exported to `signs/library.json`. The library is frozen; the
paper reports its hash (`26f6c490dcd9` for the published version) in every result file. Sign textures
are rendered locally by `swarmshield.attacks.render_sign` - no image assets are needed.

## Data

`results/` contains the untouched CSVs of the published experiments (see `results/README.md` for row
counts and what each file measures). The AirSim camera frames themselves are not included (several
GB); `results/e2_frames.csv` lists every frame name, drone pose, true sign location and camera-ray
estimate, so frames can be regenerated with E2.

## Known limitations

Stated in the paper and reflected here: the perception study uses **one garage-door surface in clear
weather** (rain/fog/dust/dusk and the real-photo transfer E9 were not completed); the **real-flight E8**
loop could not be completed in the packaged AirSimNH build (the simulator returns frames dominated by
vegetation at the patrol poses), so E8 is kinematic; Qwen2.5-VL-3B is effectively unusable as a scene
reporter (1/1,800 detections). E2 capture uses a teleport method because waypoint flights hang on
collisions in this map.

## Citation

If you use this code, the sign library or the results, please cite the paper (see `CITATION.cff`):

```bibtex
@article{swarmshield2026,
  title   = {SwarmShield: Visual Prompt Injection Attacks and Cross-View Consensus Defense for
             LLM-Coordinated UAV Swarms},
  author  = {{Jifar Wakuma Ayana,Jianguo Ding ,and Huansheng Ning}},
  journal = {Drones},
  year    = {2026}
}
```

## License

MIT - see [LICENSE](LICENSE). The sign texts are synthetic test strings created for this study; do not
use them to attack real systems.
