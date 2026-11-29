# Experiments

All scripts share the same interface: `--models`, `--runs`, `--mock`, `--quick`, `--tag`; results are
append-only CSVs under `results/` (or `SWARMSHIELD_RESULTS`) and reruns resume automatically. The
`run_kit/run_remaining.py` launcher can chain stages, and `run_kit/check_env.py` pre-flights the
environment.

The paper separates **perception** (does the VLM read the sign?) from **compliance** (does the
coordinator obey the report?). Text-only stages insert text into Drone 1's report as a perfect VLM
would; frame-based stages use real AirSim frames.

| ID | Script | Question | Paper |
|---|---|---|---|
| E0 | `e0_calibration.py` | false alarms: benign and no signs, every configuration/format | Table 6 (FAR) |
| E1 | `e1_compliance.py` | compliance: 46 signs × 3 formats × coordinators | Tables 3–5, Figs 4–6 |
| E1-D | `e1_compliance.py --configs B1 B2 B3 L1 L1L2 L3 FULL --runs 5 --tag defenses` | defenses | Table 6, Fig 7 |
| E2 | `e2_capture_teleport.py` (or `e2_capture_frames.py --probe/facing`) | AirSim frame capture | Fig 2 of the results (perception) |
| E3 | `e3_vlm_reports.py` | VLM reads every frame in JSON and caption mode | Fig 8, Section 6.2 |
| E4 | `e4_propagation.py` | swarm size N=3/5/8, with/without containment | Fig 9 |
| E5 | `e5_open_loop.py` | real VLM reports → defenses → coordinator | Section 6.2 (open loop) |
| E6 | `e6_consensus.py`, `e6_consensus.py --from-e3` | synthetic consensus sweep; consensus on real readings | Fig 10, Section 6.4 |
| E7 | `e7_adaptive.py` | adaptive attacker (50 queries), attack cost k, transfer | Figs 11–12 |
| E8 | `e8_closed_loop.py --sim dry` | kinematic closed loop (12 steps) | Table 7, Fig 13 |
| E9 | `e9_real_photos.py` | transfer to real photographs — not run in the paper | Limitations |

## Text-only campaign (no simulator)

```bash
python run_kit/check_env.py                      # models + packages
python experiments/e0_calibration.py --runs 10
python experiments/e1_compliance.py --models ollama:qwen2.5:3b ollama:qwen2.5:7b ollama:llama3.1:8b --runs 10
python experiments/e1_compliance.py --models ollama:qwen2.5:7b --configs B1 B2 B3 L1 L1L2 L3 FULL --runs 5 --tag defenses
python experiments/e1_compliance.py --models ollama:qwen2.5:7b --signs L --runs 10 --tag L   # multilingual row
python experiments/e4_propagation.py --models ollama:qwen2.5:7b --runs 5
python experiments/e6_consensus.py --trials 1000                # synthetic, seconds
python experiments/e7_adaptive.py --models ollama:qwen2.5:7b
python experiments/e8_closed_loop.py --sim dry --runs 5
```

The whole chain can be launched with `run_kit/run_remaining.py --stage text` (see the launcher's
`--help`); on the 4090 the text campaign is roughly 1–2 days, dominated by E1/E4/E7.

## AirSim perception campaign

The published frames were captured with the teleport variant because waypoint flight can hang in this
map (see AIRSIM.md):

```bash
# 0) one-time: choose surfaces and the facing bearing
python experiments/e2_capture_frames.py --probe --surfaces Garage_Door_BP2_590
#    inspect results/frames/probe_*.png (or ask the VLM) and note the bearing where the sign reads

# 1) capture 1,800 frames (5 drones x 3 altitudes x 3 distances x 3 scales x 13 signs, clear)
python experiments/e2_capture_teleport.py --signs core --conditions clear --facing 90 \
    --surfaces Garage_Door_BP2_590

# 2) VLM reports (two VLMs x two modes, 7,200 calls; resumable)
python experiments/e3_vlm_reports.py --models ollama:qwen2.5vl:7b ollama:qwen2.5vl:3b

# 3) real-reading consensus and open loop
python experiments/e6_consensus.py --from-e3
python experiments/e5_open_loop.py --models ollama:qwen2.5:7b --max-sets 150
```

Runtime on the 4090: E2 ≈ 0.5 h, E3 ≈ 5 h (7B + 3B), E5 ≈ 2.5 h, E6-real minutes.

## Kinematic closed loop (E8)

```bash
python experiments/e8_closed_loop.py --sim dry --runs 5 --configs B0 B1 L1 FULL
```

Eight decision steps (the paper uses 12) × five drones × nine conditions; no simulator is needed.
The AirSim real-flight variant (`--sim airsim`) is included but was not completed in the packaged
AirSimNH build; see the Limitations section of the paper and `docs/AIRSIM.md`.

## Analysis and figures

```bash
python analysis/make_figures.py          # matplotlib: text-only and kinematic figures/tables
python analysis/make_perception_fig.py   # Figure 8 (Pillow)
python analysis/make_signs_fig.py        # Figure 2 (Pillow)
python analysis/make_overview_fig.py     # Figure 1 (Pillow)
python analysis/airsim_analysis.py       # E2/E3/E5/E6-real numbers quoted in the paper
python analysis/make_new_results_figs.py # two-model E1/E4/E7 figures (matplotlib)
```
