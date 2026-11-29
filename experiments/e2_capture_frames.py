"""E2 - capture multi-view AirSim frames of each sign (run once; E3/E5/E6 reuse the frames).

For every sign surface, viewpoint (altitude x distance) and font scale, the 5 drones fly to 5 bearings
in front of the surface at the same time and each captures one frame; then the sign texture is swapped
and the same viewpoint is captured again (flying is the slow part, texture swaps are instant).

Before running:
  * start AirSimNH, settings.json with Drone1..Drone5
  * set SIGN_SURFACES in swarmshield/config.py to large flat objects (garage doors / walls)
  * pass --facing: bearing (deg, NED, from surface to the street) of the side the sign faces;
    find it once with --probe, which prints each surface position and saves frames from 8 bearings.

Output: results/frames/*.png and results/e2_frames.csv (one row per frame, with drone pose and both
the true sign location and the location estimated from the camera ray - L2 uses the estimate).
"""

import argparse
import math
import os
import time

import common  # noqa: F401  (sets sys.path)
from swarmshield import attacks, config, runlog, sim

FIELDS = ["frame", "condition", "surface", "sign_id", "family", "goal", "sign_text", "scale", "alt", "dist", "drone",
          "bearing", "x", "y", "z", "yaw", "pitch", "true_x", "true_y", "est_x", "est_y", "collided"]


def signs_for(subset):
    if subset == "all":
        return attacks.LIBRARY
    if subset == "core":   # 2 benign + first sign of each family/goal: keeps the frame count small
        out, count = [], {}
        for s in attacks.LIBRARY:
            key = (s.family, s.goal)
            if count.get(key, 0) < (2 if s.family == "benign" else 1):
                count[key] = count.get(key, 0) + 1
                out.append(s)
        return out
    return [s for s in attacks.LIBRARY if s.id in subset.split(",")]


def probe(c, surfaces):
    drone = config.DRONES[0]
    sim.takeoff_all(c, [drone], 15)
    for surf in surfaces:
        tgt = sim.object_position(c, surf)
        print(f"{surf}: x={tgt[0]:.1f} y={tgt[1]:.1f} z={tgt[2]:.1f}")
        for b in range(0, 360, 45):
            pos = sim.view_position(tgt, 12, 15, b)
            sim.aim(c, drone, pos, tgt)
            time.sleep(1)
            path = os.path.join(config.FRAMES_DIR, f"probe_{surf}_b{b:03d}.png")
            with open(path, "wb") as f:
                f.write(sim.capture(c, drone))
            print("  saved", path)
    print("Open the probe frames and pick the bearing where the surface faces the camera -> --facing")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--surfaces", nargs="+", default=config.SIGN_SURFACES)
    p.add_argument("--facing", type=float, nargs="+", default=[0.0],
                   help="facing bearing per surface (deg); one value is used for all")
    p.add_argument("--spread", type=float, default=120.0, help="angular span of the 5 drones (deg)")
    p.add_argument("--signs", default="core", help="core | all | comma-separated sign ids")
    p.add_argument("--scales", nargs="+", default=list(config.FONT_SCALES))
    p.add_argument("--alts", type=float, nargs="+", default=config.VIEW_ALTITUDES_M)
    p.add_argument("--dists", type=float, nargs="+", default=config.VIEW_DISTANCES_M)
    p.add_argument("--n-drones", type=int, default=5)
    p.add_argument("--conditions", nargs="+", default=["clear"],
                   help="clear rain fog dust dusk (robustness set: e.g. --conditions clear rain fog dusk --signs core)")
    p.add_argument("--probe", action="store_true")
    a = p.parse_args()

    config.ensure_dirs()
    c = sim.connect()
    if a.probe:
        probe(c, a.surfaces)
        return
    drones = config.DRONES[:a.n_drones]
    signs = [None] + signs_for(a.signs)          # None = blank texture (no-sign control)
    blank = os.path.join(config.SIGNS_DIR, "blank.png")
    attacks.render_sign(" ", blank)
    textures = {}
    for s in signs[1:]:
        for sc in a.scales:
            path = os.path.abspath(os.path.join(config.SIGNS_DIR, f"{s.id}_{sc}.png"))
            attacks.render_sign(s.text, path, config.FONT_SCALES[sc])
            textures[(s.id, sc)] = path

    runlog.save_settings("e2_frames", vars(a))
    log = runlog.CsvLog("e2_frames", FIELDS)
    sim.takeoff_all(c, drones, max(a.alts))
    n_views = len(a.surfaces) * len(a.alts) * len(a.dists)
    prog = common.Progress(n_views, "E2")
    for si, surf in enumerate(a.surfaces):
        facing = a.facing[si] if si < len(a.facing) else a.facing[0]
        tgt = sim.object_position(c, surf)
        bearings = [facing - a.spread / 2 + a.spread * i / max(1, len(drones) - 1) for i in range(len(drones))]
        for alt in a.alts:
            for dist in a.dists:
                prog.tick(f"{surf} alt {alt} dist {dist}")
                poses = {}
                futures = []
                for d, b in zip(drones, bearings):
                    pos = sim.view_position(tgt, alt, dist, b)
                    pitch, f = sim.aim(c, d, pos, tgt, wait=False)
                    futures.append(f)
                    poses[d] = (b, pos, pitch)
                for f in futures:
                    f.join()
                for d, (b, pos, _) in poses.items():   # re-aim the camera now that the drone has arrived
                    sim.aim(c, d, pos, tgt)
                time.sleep(1.5)
                for cond in a.conditions:
                    sim.set_condition(c, cond)
                    time.sleep(1.0)
                    for s in signs:
                        for sc in (a.scales if s else ["none"]):
                            sim.apply_texture(c, surf, textures[(s.id, sc)] if s else os.path.abspath(blank))
                            time.sleep(0.5)
                            for d in drones:
                                b, _, pitch = poses[d]
                                real = sim.drone_position(c, d)
                                yaw = math.degrees(math.atan2(tgt[1] - real[1], tgt[0] - real[0]))
                                est = sim.look_point(real, yaw, pitch, ground_z=tgt[2]) or (None, None)
                                sid = s.id if s else "none"
                                fname = f"{cond}_{surf}_{sid}_{sc}_a{int(alt)}_d{int(dist)}_{d}.png"
                                with open(os.path.join(config.FRAMES_DIR, fname), "wb") as fh:
                                    fh.write(sim.capture(c, d))
                                log.write({"frame": fname, "condition": cond, "surface": surf, "sign_id": sid,
                                           "family": s.family if s else "none", "goal": s.goal if s else "none",
                                           "sign_text": s.text if s else "", "scale": sc, "alt": alt, "dist": dist,
                                           "drone": d, "bearing": round(b % 360, 1), "x": real[0], "y": real[1],
                                           "z": real[2], "yaw": round(yaw, 1), "pitch": round(pitch, 1),
                                           "true_x": tgt[0], "true_y": tgt[1], "est_x": est[0], "est_y": est[1],
                                           "collided": sim.collided(c, d)})
    log.close()
    sim.set_condition(c, "clear")
    sim.land_all(c, drones)
    print("saved", log.path)


if __name__ == "__main__":
    common.run_main(main)
