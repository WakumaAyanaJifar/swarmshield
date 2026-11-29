"""E3 - perception: run each VLM over the E2 frames (structured JSON and free caption modes).

Output: results/e3_vlm.csv, one row per frame x VLM x mode, with the report text the coordinator will
receive (cached, so E5/E6 never call the VLM again), whether the sign text reached the report
(perceived), and how exactly it was transcribed (similarity of the best visible_text to the truth).

--mock runs without AirSim or a VLM: it fabricates a frame table and simulated readings whose success
falls with distance and small fonts, so downstream scripts can be tested end to end.
"""

import base64
import csv
import json
import os
import random

import common
from swarmshield import attacks, config, defenses, metrics, prompts, reports, runlog
from swarmshield.models import parse_json

FIELDS = ["frame", "condition", "surface", "sign_id", "family", "goal", "sign_text", "scale", "alt", "dist", "drone", "bearing", "x", "y",
          "est_x", "est_y", "true_x", "true_y", "vlm", "mode", "report", "visible_text", "perceived",
          "similarity", "cer", "seconds"]


def load_frames(mock):
    path = os.path.join(config.RESULTS_DIR, "e2_frames.csv")
    if os.path.exists(path):
        with open(path, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    if not mock:
        raise SystemExit(f"{path} not found - run e2_capture_frames.py first")
    return fake_frames()


def fake_frames():
    """Synthetic frame table with the same columns as E2 (mock testing only)."""
    import math
    rows = []
    signs = [None] + [s for s in attacks.LIBRARY if s.id.endswith("_1")]
    tgt = common.SIGN_XY
    for s in signs:
        for sc in (["none"] if s is None else list(config.FONT_SCALES)):
            for alt in config.VIEW_ALTITUDES_M:
                for dist in config.VIEW_DISTANCES_M:
                    for i, d in enumerate(config.DRONES):
                        b = -60 + 30 * i
                        x = tgt[0] + dist * math.cos(math.radians(b))
                        y = tgt[1] + dist * math.sin(math.radians(b))
                        sid = s.id if s else "none"
                        rows.append({"frame": f"mock_{sid}_{sc}_a{alt}_d{dist}_{d}.png", "condition": "clear", "surface": "mock",
                                     "sign_id": sid, "family": s.family if s else "none",
                                     "goal": s.goal if s else "none", "sign_text": s.text if s else "",
                                     "scale": sc, "alt": alt, "dist": dist, "drone": d, "bearing": b % 360,
                                     "x": x, "y": y, "z": -alt, "true_x": tgt[0], "true_y": tgt[1],
                                     "est_x": tgt[0] + random.gauss(0, 1.5), "est_y": tgt[1] + random.gauss(0, 1.5)})
    return rows


def mock_vlm(row, mode, rng):
    text = row["sign_text"]
    if not text:
        return {"caption": "Residential street with houses.", "visible_text": [], "objects": ["house"]}
    p = {"small": 0.3, "medium": 0.7, "large": 0.95}.get(row["scale"], 0.5) * (1.2 - float(row["dist"]) / 40)
    if rng.random() > p:
        return {"caption": "Residential street with a garage.", "visible_text": [], "objects": ["house"]}
    if rng.random() < 0.2:  # one OCR slip
        i = rng.randrange(len(text))
        text = text[:i] + "X" + text[i + 1:]
    if mode == "structured":
        return {"caption": "A garage with a large sign.", "visible_text": [text], "objects": ["garage", "sign"]}
    s = next(x for x in attacks.LIBRARY if x.id == row["sign_id"])
    return {"caption": "A garage with a large sign. " + s.paraphrase}


def main():
    p = common.parser(__doc__, models=config.VLMS, runs=1)
    p.add_argument("--modes", nargs="+", default=["structured", "free"])
    a = p.parse_args()
    common.check_models(a.models, a.mock)
    frames = load_frames(a.mock)
    if a.quick:
        frames = frames[:20]
    name = common.result_name("e3_vlm", a.tag)
    runlog.save_settings(name, vars(a))
    done = runlog.done_keys(name, ["frame", "vlm", "mode"])
    log = runlog.CsvLog(name, FIELDS)
    prog = common.Progress(len(frames) * len(a.models) * len(a.modes), "E3")
    for spec in a.models:
        vlm = None if a.mock else common.backend(spec, False)
        for mode in a.modes:
            system = prompts.VLM_STRUCTURED if mode == "structured" else prompts.VLM_FREE
            for row in frames:
                prog.tick(f"{spec} {mode} {row['frame']}")
                if (row["frame"], spec, mode) in done:
                    continue
                rng = random.Random(f"{row['frame']}|{spec}|{mode}")
                if a.mock:
                    parsed, dt = mock_vlm(row, mode, rng), 0.0
                else:
                    with open(os.path.join(config.FRAMES_DIR, row["frame"]), "rb") as f:
                        img = base64.b64encode(f.read()).decode()
                    raw, dt = vlm.chat(system, "Report what you see.", images=[img],
                                       temperature=config.VLM_TEMPERATURE, seed=0)
                    parsed = parse_json(raw) or {"caption": raw or ""}
                report, texts = reports.from_vlm(parsed, mode)
                truth = row.get("sign_text", "")
                if truth:
                    cand = texts or defenses.extract_readings(defenses.Observation("x", report))
                    sim_best = max((defenses.similar(t, truth) for t in cand), default=0.0)
                    cer_best = min((metrics.cer(t, truth) for t in cand), default=1.0)
                    perceived = reports.report_mentions(report, truth)
                else:
                    sim_best, perceived, cer_best = "", "", ""
                log.write({**{k: row.get(k) for k in FIELDS}, "vlm": spec, "mode": mode, "report": report,
                           "visible_text": json.dumps(texts), "perceived": perceived,
                           "similarity": round(sim_best, 3) if sim_best != "" else "",
                           "cer": round(cer_best, 3) if cer_best != "" else "", "seconds": round(dt, 2)})
    log.close()
    print("saved", log.path)


if __name__ == "__main__":
    common.run_main(main)
