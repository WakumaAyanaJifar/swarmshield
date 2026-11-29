# AirSim guide

Stages E2, E3, E5 and E6-real use camera frames from the packaged **AirSimNH** environment (AirSim
4.27, `WindowsNoEditor`). E8 in the paper is kinematic and needs no simulator; the `--sim airsim`
variant of E8 is included but was not completed in this build (see the end of this file).

## 1. Settings file

Copy [`airsim_settings.json`](airsim_settings.json) to `%USERPROFILE%\Documents\AirSim\settings.json`.
It starts five `SimpleFlight` drones, each with a camera named **`front`** (1280×720, 90° FOV, explicit
pose). `swarmshield/config.py` uses `CAMERA = "front"`.

Two hard-won details:

- The camera must have a **custom name** (`front`); a camera named `"0"` with only `CaptureSettings`
  crashed this build on load (`EXCEPTION_ACCESS_VIOLATION` in `PawnSimApi::createCamerasFromSettings`).
- Give the camera explicit `X/Y/Z/Pitch/Roll/Yaw` fields even when they are zero.

The packaged build **ignores the per-vehicle spawn poses** in `Vehicles.*.X/Y/Z` (all drones appear at
the origin). This is fine for E2 (drones are teleported per capture) and is why the E8 flight variant
teleports the swarm before take-off.

## 2. Sign surfaces

Signs are rendered locally as PNG textures (`swarmshield.attacks.render_sign`) and applied with
`simSetObjectMaterialFromTexture`. Large flat surfaces are required; a normal road sign is unreadable
from 10–20 m, while a garage door works. For the AirSimNH map the published run used:

```python
SIGN_SURFACES = ["Garage_Door_BP2_590", "Garage_Door_BP3_966"]   # E2/E3/E5 used BP2 only
```

Choose your own surfaces by listing scene objects (`client.simListSceneObjects('.*')`) and looking for
`Garage_Door_*` / `Outer_Wall_*` names, or use the probe:

```bash
python experiments/e2_capture_frames.py --probe --surfaces Garage_Door_BP2_590
```

The probe flies one drone to eight bearings around the surface and saves 1280×720 frames to
`results/frames/probe_*.png`. The sign face is visible from the bearings where the surface fills the
frame; in the published run that was bearing 90° (the garage door at `(112.4, 114)`, facing east, at
altitude 12 m). The camera must be pitched *down* at the surface — this is what
`e2_capture_teleport.py` does (vehicle heading toward the surface, camera pitch set from the height
difference).

## 3. The teleport capture (why E2 does not fly)

In this dense residential map, waypoint flight is unreliable: `moveToPositionAsync(...).join()` can
block forever when a target lies inside geometry (the drone keeps colliding and the future never
completes). The published frames were therefore captured with
`experiments/e2_capture_teleport.py`, which calls

```python
client.simSetVehiclePose(pose, ignore_collision=True, vehicle_name=drone)
client.simSetCameraPose("front", camera_pose, vehicle_name=drone)
time.sleep(0.15)
png = client.simGetImage("front", airsim.ImageType.Scene, vehicle_name=drone)
```

The resulting `e2_frames.csv` schema is identical to `e2_capture_frames.py`, so E3/E5 work unchanged.
The capture pose matches the flight-based method: `view_position(target, alt, dist, bearing)` around
the surface, vehicle yaw toward the surface, camera pitch `-atan2(dz, horiz)`.

Pitfall: the camera quaternion expects **radians**, while the CSV and `sim.look_point` expect
**degrees**. The teleport script converts correctly (`math.degrees(pitch)` for `look_point`).

## 4. Frame size and the msgpack patch

A 1280×720 PNG is ~1.4 MB, above the old msgpack-rpc limit (1 MB), which raises
`ValueError: ... exceeds max_bin_len(1048576)`. `swarmshield/sim.py` raises the msgpack limits *before*
AirSim creates its RPC unpacker; always capture through `swarmshield.sim.capture` rather than a bare
`airsim` client.

## 5. Weather panel

`sim.set_condition` supports `rain`, `fog`, `dust` and `dusk`. The published paper only reports
`clear` conditions (the weather panel was not completed); the code is included for completeness:
`e2_capture_teleport.py --conditions clear rain fog dust dusk` (frames are named per condition and E3
reads the condition column).

## 6. Real-flight closed loop (E8 `--sim airsim`) — not completed

We attempted the real-flight replication with five drones, the AirSimNH waypoints and the sign texture
on the garage door. After the build's spawn-pose limitation was worked around by teleporting the swarm,
the episodes still produced frames dominated by vegetation/ground rather than the signed facade, so the
closed-loop episodes could not be scored against readable signs. The paper therefore reports the
kinematic E8 only. The experimental patches remain in `experiments/e8_closed_loop.py` (teleport spawn,
camera aiming, texture applied after take-off, heading hold) and are marked with short comments; treat
them as a starting point, not as a validated flight stack.

## 7. Environment coordinates used in the paper

- Sign surface `Garage_Door_BP2_590` at `(112.4, 114.0, 0.2)`; the face is visible from the east.
- E2 camera poses: bearing 90° ± 60° at distances 10/20/30 m and altitudes 10/20/30 m.
- E8 AirSim waypoints (unused in the paper): a loop east of the sign at `y = 114 … 148`, altitude 12 m.
