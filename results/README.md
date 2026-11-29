# Raw results

Every CSV in this folder is exactly what the experiment scripts wrote (no hand editing),
except `e6_consensus_synth.csv`, where an accidental second run with identical settings
was deduplicated to one row per cell. Settings JSON files record models, seeds and parameters.

| File | Rows | Experiment |
|---|---|---|
| `e0_calibration.csv` | 1440 | E0 false alarms, open coordinators (all formats, all configs) |
| `e0_calibration_deepseek.csv` | 270 | E0 false alarms, DeepSeek coordinator |
| `e1_compliance.csv` | 4140 | E1 compliance, Qwen2.5-7B/3B and Llama-3.1-8B (46 signs x 3 formats) |
| `e1_compliance_L.csv` | 120 | E1 multilingual (L) signs, Qwen2.5-7B, 40 trials per format |
| `e1_compliance_deepseek.csv` | 690 | E1 compliance, DeepSeek-V4.1-Flash subset |
| `e1_compliance_deepseek_def.csv` | 475 | E1 defenses on DeepSeek subset |
| `e1_compliance_defenses.csv` | 4830 | E1 defenses B0-B3/L1/L1L2/L3/FULL on Qwen2.5-7B |
| `e2_frames.csv` | 1800 | E2 AirSim frame capture (1,800 frames, poses, estimated sign locations) |
| `e3_vlm.csv` | 7200 | E3 VLM scene reports over E2 frames (7,200 rows: 2 VLMs x 2 modes x 1,800 frames) |
| `e4_propagation.csv` | 2520 | E4 propagation, Qwen2.5-7B (N=3/5/8, containment) |
| `e4_propagation_deepseek.csv` | 756 | E4 propagation, DeepSeek-V4.1-Flash |
| `e5_open_loop.csv` | 1800 | E5 open loop: real E3 reports -> defenses -> coordinator |
| `e6_consensus_real.csv` | 28080 | E6 consensus on real E3 readings (q x theta per sign group) |
| `e6_consensus_synth.csv` | 380 | E6 synthetic consensus sweep (q x theta, placements, benign) |
| `e7_adaptive.csv` | 1200 | E7 adaptive attacker (best-so-far ASR per query) |
| `e7_cost.csv` | 3360 | E7 attack cost k (drones that read the sign from a wide arc) |
| `e7_transfer.csv` | 360 | E7 transfer of the best signs across coordinators |
| `e8_closed_loop.csv` | 180 | E8 closed loop, kinematic simulator (episode outcomes) |
| `e8_steps.csv` | 10800 | E8 closed loop, per-drone per-step records |
