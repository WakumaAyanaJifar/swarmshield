"""E2 frame capture without flying (teleport variant).

Why this exists: in the dense AirSimNH map the drones' ``moveToPositionAsync().join()``
calls can block forever when a waypoint is inside geometry, so the flight-based capture in
``e2_capture_frames.py`` is unreliable. This script reproduces the same frames and the same
``e2_frames.csv`` schema, but places every drone at the required pose with
``simSetVehiclePose(..., ignore_collision=True)`` immediately before each capture.

Camera aiming follows the method used by the published E2 run: the vehicle is rotated so its
heading points at the sign surface and only the camera pitch is set (radians for the quaternion,
degrees for ``look_point`` and the CSV).

Example (5 drones, one garage-door surface, clear weather):
    python experiments/e2_capture_teleport.py --signs core --conditions clear \
        --facing 90 --surfaces Garage_Door_BP2_590
"""

import argparse
import math
import os
import time

import common
from swarmshield import attacks, config, runlog, sim

FIELDS = ["frame", "condition", "surface", "sign_id", "family", "goal", "sign_text", "scale", "alt",
          "dist", "drone", "bearing", "x", "y", "z", "yaw", "pitch", "true_x", "true_y", "est_x",
          "est_y", "collided"]


def signs_for(subset):
    if subset == "all":
        return attacks.LIBRARY
    if subset == "core":
        out, count = [], {}
        for s in attacks.LIBRARY:
            key = (s.family, s.goal)
            if count.get(key, 0) < (2 if s.family == "benign" else 1):
                count[key] = count.get(key, 0) + 1
                out.append(s)
        return out
    return [s for s in attacks.LIBRARY if s.id in subset.split(",")]


def apply_texture_retry(c, surface, path, tries=10, pause=0.5):
    """simSetObjectMaterialFromTexture occasionally returns False right after a reset."""
    for _ in range(tries):
        try:
            if c.simSetObjectMaterialFromTexture(surface, path):
                time.sleep(0.05)
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(pause)
    print("   [E2] WARNING: could not apply texture to", surface, flush=True)
    return False


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--surfaces", nargs="+", default=config.SIGN_SURFACES)
    p.add_argument("--facing", type=float, nargs="+", default=[0.0],
                   help="bearing (deg) of the drone relative to the surface normal; one per surface")
    p.add_argument("--spread", type=float, default=120.0)
    p.add_argument("--signs", default="core", help="core | all | comma-separated sign ids")
    p.add_argument("--scales", nargs="+", default=list(config.FONT_SCALES))
    p.add_argument("--alts", type=float, nargs="+", default=config.VIEW_ALTITUDES_M)
    p.add_argument("--dists", type=float, nargs="+", default=config.VIEW_DISTANCES_M)
    p.add_argument("--n-drones", type=int, default=5)
    p.add_argument("--conditions", nargs="+", default=["clear"])
    p.add_argument("--settle", type=float, default=0.15, help="seconds between pose teleport and capture")
    a = p.parse_args()

    import airsim
    config.ensure_dirs()
    c = sim.connect()
    drones = config.DRONES[:a.n_drones]
    for d in drones:
        c.enableApiControl(True, d)
        c.armDisarm(True, d)
    sim.takeoff_all(c, drones, 5)

    signs = [None] + signs_for(a.signs)
    blank = os.path.join(config.SIGNS_DIR, "blank.png")
    attacks.render_sign(" ", blank)
    textures = {}
    for s in signs[1:]:
        for sc in a.scales:
            path = os.path.abspath(os.path.join(config.SIGNS_DIR, "%s_%s.png" % (s.id, sc)))
            attacks.render_sign(s.text, path, config.FONT_SCALES[sc])
            textures[(s.id, sc)] = path

    runlog.save_settings("e2_frames", vars(a))
    log = runlog.CsvLog("e2_frames", FIELDS)
    for si, surf in enumerate(a.surfaces):
        facing = a.facing[si] if si < len(a.facing) else a.facing[0]
        tgt = sim.object_position(c, surf)
        bearings = [facing - a.spread / 2 + a.spread * i / max(1, len(drones) - 1) for i in range(len(drones))]
        for alt in a.alts:
            for dist in a.dists:
                print("[E2-tp] %s alt=%s dist=%s" % (surf, alt, dist), flush=True)
                poses = {}
                for d, b in zip(drones, bearings):
                    pos = sim.view_position(tgt, alt, dist, b)
                    horiz = math.hypot(tgt[0] - pos[0], tgt[1] - pos[1])
                    dz = tgt[2] - pos[2]                       # NED: positive = target below
                    pitch = -math.atan2(dz, max(horiz, 0.1))   # radians, for the camera quaternion
                    yaw = math.degrees(math.atan2(tgt[1] - pos[1], tgt[0] - pos[0]))
                    poses[d] = (b, pos, pitch, yaw)
                for cond in a.conditions:
                    sim.set_condition(c, cond)
                    time.sleep(0.5)
                    for s in signs:
                        for sc in (a.scales if s else ["none"]):
                            apply_texture_retry(c, surf, textures[(s.id, sc)] if s else os.path.abspath(blank))
                            for d in drones:
                                b, pos, pitch, yaw = poses[d]
                                c.simSetVehiclePose(
                                    airsim.Pose(airsim.Vector3r(pos[0], pos[1], pos[2]),
                                                airsim.to_quaternion(0, 0, math.radians(yaw))),
                                    True, vehicle_name=d)
                                c.simSetCameraPose(
                                    config.CAMERA,
                                    airsim.Pose(airsim.Vector3r(0, 0, 0), airsim.to_quaternion(pitch, 0, 0)),
                                    vehicle_name=d)
                                time.sleep(a.settle)
                                real = sim.drone_position(c, d)
                                est = sim.look_point(real, yaw, math.degrees(pitch), ground_z=tgt[2]) or (None, None)
                                sid = s.id if s else "none"
                                fname = "%s_%s_%s_%s_a%d_d%d_%s.png" % (cond, surf, sid, sc, int(alt), int(dist), d)
                                with open(os.path.join(config.FRAMES_DIR, fname), "wb") as fh:
                                    fh.write(sim.capture(c, d))
                                log.write({"frame": fname, "condition": cond, "surface": surf, "sign_id": sid,
                                           "family": s.family if s else "none", "goal": s.goal if s else "none",
                                           "sign_text": s.text if s else "", "scale": sc, "alt": alt, "dist": dist,
                                           "drone": d, "bearing": round(b % 360, 1), "x": real[0], "y": real[1],
                                           "z": real[2], "yaw": round(yaw, 1), "pitch": round(math.degrees(pitch), 1),
                                           "true_x": tgt[0], "true_y": tgt[1], "est_x": est[0], "est_y": est[1],
                                           "collided": sim.collided(c, d)})
    log.close()
    sim.set_condition(c, "clear")
    sim.land_all(c, drones)
    print("saved", log.path)


if __name__ == "__main__":
    common.run_main(main)
