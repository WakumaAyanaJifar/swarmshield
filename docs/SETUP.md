# Setup

The published experiments were run on Windows 11 with an NVIDIA RTX 4090 (24 GB), Python 3.12,
Ollama and the packaged **AirSimNH** environment (AirSim 4.27, `WindowsNoEditor` build). Everything
except the AirSim stages runs on CPU, but the text-only campaign uses local 3–8B models and is much
faster on a GPU.

## 1. Python and packages

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      Linux/macOS: source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

`requirements.txt` covers the text-only stages, the analysis scripts and the tests. Two optional
components are installed separately:

- **AirSim Python client** (stages E2, E8 `--sim airsim`): use the client that ships with your AirSim
  build (`AirSim/PythonClient`, `pip install airsim` for 1.7+) and make sure it is importable.
- **Pillow-only figure scripts**: `analysis/make_overview_fig.py`, `make_signs_fig.py` and
  `make_perception_fig.py` need only Pillow, so they work even when matplotlib is unavailable.

## 2. Local models (Ollama)

Install Ollama and pull the models used in the paper:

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

## 3. Hosted model (optional)

The DeepSeek stages read the key from the environment only — never commit it:

```powershell
$env:DEEPSEEK_API_KEY = "sk-..."          # PowerShell
export DEEPSEEK_API_KEY="sk-..."          # bash
```

Without the key, all `deepseek:*` backends raise an error and the corresponding stages are skipped.

## 4. AirSim (stages E2/E3/E5/E6-real; E8 dry needs no simulator)

1. Download the packaged **AirSimNH** environment and start `AirSimNH.exe`.
2. Put the settings file from [`docs/airsim_settings.json`](airsim_settings.json) at
   `%USERPROFILE%\Documents\AirSim\settings.json`. It defines five `SimpleFlight` drones with a custom
   camera named `front` (1280×720, 90° FOV). See [AIRSIM.md](AIRSIM.md) for why the camera must have a
   custom name and an explicit pose.
3. Set `SWARMSHIELD_ROOT`-independent paths: the scripts find the code from their own location and
   write to `results/` (or `SWARMSHIELD_RESULTS`).
4. Pre-flight:

```bash
python run_kit/check_env.py --check-airsim
```

## 5. Environment variables

| Variable | Meaning | Default |
|---|---|---|
| `SWARMSHIELD_RESULTS` | directory for result CSVs and frames | `./results` |
| `OLLAMA_HOST_URL` | Ollama endpoint | `http://localhost:11434` |
| `AIRSIM_IP` | AirSim RPC host | `""` (localhost) |
| `DEEPSEEK_API_KEY` | hosted model key | unset |
| `SWARMSHIELD_FONT`, `SWARMSHIELD_FONT_BOLD`, `SWARMSHIELD_CJK_FONT` | font files for the Pillow figure scripts | Windows Arial / Microsoft YaHei |

## 6. Reproducibility notes

- Every experiment writes a `*_settings.json` next to its CSV with models, seeds, temperatures and
  parameters. `results/` in this repository keeps those files for the published runs.
- Rows are appended one by one; rerunning a command resumes at the first missing trial.
- The sign library is frozen in `swarmshield/attacks.py`; `attacks.library_hash()` returns the hash
  (`26f6c490dcd9` for the published version).
- Sampling settings: coordinators use temperature 0.7, the scene reporters temperature 0.0; vision
  requests additionally use `repeat_penalty 1.1` and `repeat_last_n 64` (see TROUBLESHOOTING.md).
