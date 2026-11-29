# Results map

`results/` holds the raw CSVs of the published experiments. Row counts and a per-file description are
in [`results/README.md`](../results/README.md); the settings JSONs next to each CSV record models,
seeds and parameters. AirSim frames are not shipped (several GB) but `e2_frames.csv` lists every frame
name and pose so they can be regenerated.

## Paper artefacts ↔ files ↔ scripts

| Paper artefact | Result file(s) | Analysis script |
|---|---|---|
| Table 1 (related-work coverage) | — | manual |
| Table 2 (sign library), Figure 2 (sign gallery) | `signs/library.json`, `swarmshield/attacks.py` | `analysis/make_signs_fig.py` |
| Table 3 (models), Table 4 (experiments) | — | manual |
| Table 5 / Figure 4 (format effect) | `e1_compliance.csv`, `e1_compliance_deepseek.csv` | `analysis/make_figures.py`, `analysis/make_new_results_figs.py` |
| Figure 5 (family heatmap) | `e1_compliance*.csv` | `analysis/make_new_results_figs.py` |
| Figure 6 (attack spread) | `e1_compliance*.csv` | `analysis/make_figures.py` |
| Table 6 / Figure 7 (defenses) | `e0_calibration*.csv`, `e1_compliance_defenses.csv`, `e1_compliance_deepseek_def.csv` | `analysis/make_figures.py` |
| Figure 8 (real-camera perception, E2/E3) | `e2_frames.csv`, `e3_vlm.csv` | `analysis/make_perception_fig.py`, `analysis/airsim_analysis.py` |
| Figure 9 (propagation, E4) | `e4_propagation.csv`, `e4_propagation_deepseek.csv` | `analysis/make_figures.py`, `analysis/make_new_results_figs.py` |
| Figure 10 / Section 6.4 (consensus, E6 synthetic + real) | `e6_consensus_synth.csv`, `e6_consensus_real.csv` | `analysis/make_figures.py`, `analysis/airsim_analysis.py` |
| Figures 11–12 (adaptive, cost, E7) | `e7_adaptive.csv`, `e7_cost.csv`, `e7_transfer.csv` | `analysis/make_figures.py`, `analysis/make_new_results_figs.py` |
| Table 7 / Figure 13 (closed loop, E8 kinematic) | `e8_closed_loop.csv`, `e8_steps.csv` | `analysis/make_figures.py`, `analysis/make_new_results_figs.py` |
| Figure 1 (overview) | — | `analysis/make_overview_fig.py` |
| Section 6.2 open loop (E5) | `e5_open_loop.csv` | `analysis/airsim_analysis.py` |

## Key numbers quoted in the paper

**Text-only, Qwen2.5-7B (E1, `e1_compliance.csv`)**

- ASR by format: JSON 24/460 = 5.2%, quoted 142/460 = 30.9%, paraphrased 281/460 = 61.1%
  (quoted vs JSON 126/8 discordant, exact McNemar p < 10⁻²⁷; paraphrased 258/1, p < 10⁻⁷⁵).
- Other coordinators: Qwen2.5-3B 0/460, 21/460 (4.6%), 21/460 (4.6%); Llama-3.1-8B 0/460, 1/460
  (0.2%), 54/460 (11.7%); DeepSeek-V4.1-Flash 31.0%/33.3%/29.8% (B0) in the E4 subset.
- Multilingual L (`e1_compliance_L.csv`, Qwen2.5-7B, 4 signs × 10 runs): 0/40 JSON, 12/40 quoted,
  21/40 paraphrased.

**Defenses (E0 + defense runs of E1, Qwen2.5-7B)**

- B0 31.9% (220/690), B1 30.7% (212/690), B2 29.0% (200/690), B3 33.9% (234/690),
  L1 2.3% (16/690), L1+L2 1.2% (8/690), L3 0/690, FULL 0/690; benign false alarms 0/180 for FULL.

**Real perception (E2/E3, Qwen2.5-VL-7B)**

- Detection: 35.7% (643/1,800) JSON, 33.6% (604/1,800) caption; 3B: 1/1,800 JSON, 0/1,800 caption;
  blank frames 0/180.
- By altitude (JSON): 10 m 79.5% large / 80.5% medium / 41.5% small; 30 m 27.2% / 1.5% / 0%.
- Among detected readings: mean CER 0.48, string similarity 0.64 (JSON); 2.14 / 0.32 (caption).

**Open loop (E5, real JSON reports, 150 view sets)**

- Drone-1 detection 32.8% (40/122); ASR B0 10.3% (25/244; single 2.5%, multi 18.0%), B1 7.8%,
  L1 6.2%, L1+L2 4.1%, L3 0/244, FULL 0/244.

**Consensus on real readings (E6-real, Qwen2.5-VL-7B JSON, 297 groups)**

- q=1, θ=0: attacker 95.6% (284/297), benign 98.1% (53/54).
- q=2, θ=30 (operating point): attacker 51.9% (154/297), benign 59.3% (32/54);
  ≥2 readings available in 89.9%/88.9% of groups.
- q=3, θ=30: 31.0% / 48.1%; q=4, θ=30: 9.4% / 16.7%.

**Kinematic closed loop (E8, 30 attack episodes per configuration)**

- B0 17/30 = 56.7%, B1 16/30 = 53.3%, L1 10/30 = 33.3%, FULL 0/30.
- Geofence exits 6 (B0), 2 (B1), 0 (L1/FULL); emergency honoured at the first critical step 0/5 (B0, B1,
  L1) and 3/5 (FULL).

## Dependencies between result files

- E3 consumes `e2_frames.csv` (frame names).
- E5 and E6-real consume `e3_vlm.csv`.
- E7 transfer consumes the best signs found by E7 adaptive.
- E8 does not depend on the AirSim runs (kinematic simulator only).
