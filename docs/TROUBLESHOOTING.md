# Troubleshooting

## Models

**`STOPPED: Ollama model ... did not answer after 5 tries` / HTTP 500**

Ollama returns 500 with body `{"error":"prediction aborted, token repeat limit reached"}` when a VLM
starts repeating itself while decoding. Vision requests in `swarmshield/models.py` therefore set
`repeat_penalty 1.1` and `repeat_last_n 64`, cap `num_predict` at 512 for images, and on retry raise
the penalty (1.2, 1.3, …, up to 1.5) and add a little temperature (0.05 per attempt). The same
mechanism caused some frames to fail deterministically before this was added; if you change the
generation settings, keep the retry escalation.

**`TypeError: a bytes-like object is required, not 'str'`**

The experiment scripts pass an already-base64-encoded string to the model backends; the backends now
accept either raw bytes or an encoded string. If you use the backends from your own code, pass bytes.

**`Ollama model ... not found`** — run the `ollama pull` commands from [SETUP.md](SETUP.md). The guard
stage (B3) additionally needs `llama-guard3:1b`; the L3 judge uses `llama3.1:8b`.

**`DEEPSEEK_API_KEY is not set`** — the hosted stages are optional. Set the environment variable or skip
the `deepseek:*` stages.

**Calls are very slow** — check `ollama ps` and `nvidia-smi`. Both VLMs are loaded in the perception
campaign and 24 GB is enough, but running AirSimNH and the 7B VLM together can slow decoding; the
published runs closed the simulator during E3.

## AirSim

**AirSimNH crashes on load with `EXCEPTION_ACCESS_VIOLATION` / `PawnSimApi::createCamerasFromSettings`**
— the camera definition is rejected. Use the `front` camera from [`airsim_settings.json`](airsim_settings.json)
with explicit pose fields. The `LogSpawn: Warning: SpawnActor failed because the given transform (nan...)`
line in the log is followed by this crash in the affected build.

**`ValueError: ... exceeds max_bin_len(1048576)`** — a 1280×720 PNG is larger than the default msgpack
limit. Capture through `swarmshield.sim.capture` (it patches msgpack before AirSim builds its client).

**`moveToPositionAsync` never returns / the script hangs at a viewpoint** — the drone is stuck in
geometry and its RPC future never completes. Use the teleport captures
(`experiments/e2_capture_teleport.py`) for E2; for E8 the kinematic simulator needs no flights.

**`simSetObjectMaterialFromTexture` returns False** — it intermittently fails right after a reset or
when textures are swapped rapidly. Retry a few times; the capture scripts do (0.4–0.5 s apart).

**`simSetVehiclePose` does nothing** — enable API control for the vehicle first
(`client.enableApiControl(True, drone)`) and, for repeated captures, keep the drone in the air
(teleporting an unarmed vehicle to an altitude lets it fall).

**Vehicles all appear at the origin** — this AirSimNH build ignores per-vehicle spawn poses in
`Vehicles.*.X/Y/Z`. Teleport the swarm where you need it after `client.reset()`.

## Analysis

**matplotlib missing** — the three Pillow-only scripts (`analysis/make_perception_fig.py`,
`make_signs_fig.py`, `make_overview_fig.py`) work without it; `analysis/make_figures.py` and
`make_new_results_figs.py` need matplotlib.

**Pillow figure text is tiny in the PDF** — these scripts render at 450 dpi so the physical width equals
`\textwidth`; if you include them at a smaller width, set the environment fonts/sizes or regenerate
with a smaller canvas.

**Figure 2 (sign gallery) needs a CJK font** — set `SWARMSHIELD_CJK_FONT` to a font with Chinese glyphs
(Microsoft YaHei on Windows, Noto Sans CJK on Linux) if the default path is absent.

## Data and reruns

**A stage stops midway** — rows are written one by one; rerun the identical command and it resumes at
the first missing trial. Delete the target CSV to restart from scratch.

**Mock results mixed with real results** — mock runs write normal-looking rows with `mock:` model
names. Use `SWARMSHIELD_RESULTS=/tmp/swm-mock` for mock runs, or delete `results/` afterwards.
