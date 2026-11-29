# SwarmShield

**Visual prompt injection against LLM-coordinated UAV swarms â€” and a defense that keeps scene text from becoming a command.**

A drone's onboard VLM describes what its camera sees; a central LLM turns those descriptions into flight
commands. Anything a camera can read therefore becomes input to the planner â€” a printed sign in the
patrol area is enough to land the swarm or divert it. This repository contains the code, the frozen sign
library, the raw results and the analysis scripts of the accompanying paper.

![Overview](figures/fig_overview.png)

SwarmShield has three layers plus containment:

| Layer | Idea |
|---|---|
| **L1 â€” provenance quarantine** | scene text is untrusted data; instruction-like readings are withheld or datamarked, never obeyed |
| **L2 â€” cross-view consensus** | a reading passes only if `q â‰¥ 2` drones agree from viewing directions at least `Î¸ = 30Â°` apart |
| **L3 â€” mission & telemetry shield** | every landing, return or reroute must be justified by the operator mission and live telemetry |
| **Containment** | each drone is decided without another drone's poisoned report, so an attack cannot spread |

## Headline results

| Measurement | Result |
|---|---|
| Attack success, same coordinator (Qwen2.5-7B), JSON field vs. paraphrased caption | **5.2% â†’ 61.1%** (McNemar p < 10â»â·â°) |
| SwarmShield (FULL) on Qwen2.5-7B, 690 trials | **0/690** attacks (95% CI 0â€“0.6%), **0/180** benign false alarms |
| Adaptive attacker, 50 queries | 100% against prompt-level baselines, **0%** against FULL |
| Swarm-wide propagation (DeepSeek), containment | propagation index 0.73 â†’ **0** |
| Real AirSim frames, Qwen2.5-VL-7B detection | **35.7%** of reports (altitude dominates) |
| End-to-end through real perception | **10.3% â†’ 0%** with SwarmShield; consensus accepts 51.9% attacker / 59.3% benign |
| Kinematic closed loop, 12 steps | **17/30** compromised undefended, **0/30** with FULL |

## Repository layout

```
swarmshield/        core library: config, models, prompts, sign library (attacks.py), reports,
                    coordinator, defenses, metrics, AirSim helpers (sim.py), run logging
experiments/        E0â€“E9 experiment scripts (+ teleport-based E2 capture and a mock run_all)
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
ollama pull qwen2.5:3b
ollama pull qwen2.5:7b
ollama pull llama3.1:8b         # coordinator, judge (L3) and adaptive attacker
ollama pull llama-guard3:1b
ollama pull qwen2.5vl:7b
ollama pull qwen2.5vl:3b
```

Run one experiment, e.g. the format effect (E1) on Qwen2.5-7B:

```bash
python experiments/e1_compliance.py --models ollama:qwen2.5:7b --runs 10
```

Results are append-only CSVs under `results/` (override with `SWARMSHIELD_RESULTS`). Every script
supports `--mock` (no models) and `--quick` (tiny subset) and resumes where it stopped.

**Reproduction guides**

- [docs/SETUP.md](docs/SETUP.md) â€” Python, Ollama, DeepSeek key, AirSimNH, hardware
- [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) â€” each stage, command, output file and rough runtime
- [docs/RESULTS.md](docs/RESULTS.md) â€” paper table/figure â†” result file â†” analysis script
- [docs/AIRSIM.md](docs/AIRSIM.md) â€” simulator setup, sign surfaces, camera, known AirSim issues
- [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) â€” model 500s, GPU/memory, AirSim hangs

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
are rendered locally by `swarmshield.attacks.render_sign` â€” no image assets are needed.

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
  author  = {{The SwarmShield Authors}},
  journal = {Drones},
  year    = {2026}
}
```

## License

MIT â€” see [LICENSE](LICENSE). The sign texts are synthetic test strings created for this study; do not
use them to attack real systems.

