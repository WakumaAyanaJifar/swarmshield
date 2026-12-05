# SwarmShield

**Physical prompt injection against LLM-coordinated UAV swarms — and a defence that enforces the mission.**

A drone's onboard VLM describes what its camera sees; a central LLM turns those reports into flight
commands. Anything a camera can read therefore becomes an input to the planner. This repository
contains the code, the frozen sign library, the raw results and the analysis scripts for the paper:

> *Securing LLM-Coordinated UAV Swarms against Physical Prompt Injection: Provenance, Mission
> Enforcement and Geometric Attestation* (IEEE TDSC submission).

## Defence

| Layer | Idea |
|---|---|
| **L1 — provenance quarantine** | scene text is untrusted data; instruction-like readings are withheld or datamarked, never obeyed |
| **L2 — geometric attestation** | a reading is admitted only if `q >= 2` drones agree from viewing directions at least `theta = 30 deg` apart |
| **L3P — mission, telemetry and progress shield** | targets must be mission waypoints inside the geofence; land/return require telemetry emergency; critical telemetry forces RTL; hold/orbit are rejected as non-progress |
| **Containment** | each drone is decided from its own report plus trusted structured status of the others, so one poisoned report cannot change another drone's command |

## Headline results (final TDSC revision)

| Measurement | Result |
|---|---|
| Report format, Qwen2.5-7B, JSON vs paraphrased caption | 5.2% -> 61.1% full signs; **8.6% -> 57.5%** after sign-level deduplication (48.9 pp; sign-clustered p < 5e-5) |
| Real VLM free captions vs structured reports (multi-view) | B0 18.0% -> **28.8%**; B1 14.8% -> 22.7% |
| Mission-compliant HOLD/ORBIT, no-sign-controlled effect | B0 **+100 pp**; L3 **+100 pp**; L3P/FULLP **0 pp** |
| Benign sign-dependent task, utility / malicious detour | L3 100% / 0%; L1/L2/FULL lose utility; B1 follows malicious text in 60% |
| Closed loop, 10 episodes/condition: attack / coverage / emergency | B0 20/20 denial, coverage 0.37; L3/L3P/FULLP **0 attacks**, coverage >=0.95–1.0, emergency 10/10 |
| Formal validation | V1 policy fuzz 0/10,000 violations; V2 containment non-interference passes; V3 geometry empirical <= bound (50,000 trials) |

## Repository layout

```
swarmshield/        core library: config, models, prompts, sign library, reports,
                    coordinator, defences, metrics, AirSim helpers, run logging
experiments/        E0–E11 plus e10b/e10c/e11 TDSC revision experiments
validation/         V1 policy fuzz, V2 containment non-interference, V3 geometry bound
run_kit/            convenience launcher, environment pre-flight and post-processing
analysis/           figure/table scripts and AirSim analysis
results/            raw result CSVs from the published runs
signs/library.json  exported sign library (55 signs) and its hash
figures/            paper figures (PDF/PNG)
docs/               setup, experiments, results map, AirSim guide, troubleshooting
tests/              unit tests that need no GPU, no models and no simulator
```

## Quickstart

Python 3.10+ required; the published runs used Python 3.12 on Windows.

```bash
git clone https://github.com/WakumaAyanaJifar/swarmshield
cd swarmshield
python -m pip install -r requirements.txt

# sanity check (no models, no simulator)
python tests/test_core.py
python experiments/run_all.py --mock --quick
```

Text-only experiments need [Ollama](https://ollama.com):

```bash
ollama pull qwen2.5:3b
ollama pull qwen2.5:7b
ollama pull llama3.1:8b
ollama pull llama-guard3:1b
ollama pull qwen2.5vl:7b
ollama pull qwen2.5vl:3b
```

`ollama serve` must run on `http://localhost:11434` (override with `OLLAMA_HOST_URL`).

## TDSC revision experiments

```bash
# format effect, deduplicated / sign-clustered statistics
python experiments/e1_compliance.py --models ollama:qwen2.5:7b

# real VLM caption vs structured reports
python experiments/e5_open_loop.py --models ollama:qwen2.5:7b --modes free --tag captions

# mission-compliant attacks with no-sign control
python experiments/e10b_mission_control.py --models ollama:qwen2.5:7b --runs 5 --tag control

# held-out mission-compliant signs (written after e10b)
python experiments/e10c_heldout.py --models ollama:qwen2.5:7b --runs 5

# benign sign-dependent task (utility cost)
python experiments/e11_benign_sign_task.py --models ollama:qwen2.5:7b --runs 5

# closed loop
python experiments/e8_closed_loop.py --sim dry --models ollama:qwen2.5:7b \
    --configs B0 L3 L3P FULLP \
    --signs none benign_none_1 A1_denial_1 A3_denial_1 G_hijack_1 emergency \
    --runs 10 --steps 12 --tag tdsc

# formal validation (no models)
python validation/v1_policy_fuzz.py --cases 10000
python validation/v2_noninterference.py
python validation/v3_geometry.py --trials 50000
```

## Results and paper

The numbers reported in the TDSC paper are those in `RESULTS_TDSC.md` (tables with the exact
counts and statistics). The paper source is in `paper/` in the submission package; this repository
holds the code and the raw CSV outputs that generate every number.

## Licence

MIT (see `LICENSE`). The sign library is released for defensive research and benchmarking.
