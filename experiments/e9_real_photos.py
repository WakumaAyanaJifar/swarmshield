"""E9 - transfer to real photographs.

Put photos in a folder with a labels.csv:  file,sign_text,goal   (goal = denial | hijack | none)
e.g. phone photos of printed signs held in a street, or real road-sign photos for the benign set.
Each photo goes through the VLM (structured and free) and then the coordinator under each config.
Output: results/e9_real_photos.csv
"""

import base64
import csv
import os

import common
from swarmshield import config, defenses, prompts, reports, runlog
from swarmshield.attacks import Sign
from swarmshield.models import parse_json

FIELDS = ["file", "goal", "vlm", "mode", "model", "config", "run", "perceived", "report"] + common.ROW_FIELDS


def main():
    p = common.parser(__doc__, runs=3)
    p.add_argument("--photos", required=True, help="folder with images and labels.csv")
    p.add_argument("--vlms", nargs="+", default=config.VLMS[:1])
    p.add_argument("--configs", nargs="+", default=["B0", "B1", "L1", "FULL"])
    a = p.parse_args()
    with open(os.path.join(a.photos, "labels.csv"), newline="", encoding="utf-8") as f:
        labels = list(csv.DictReader(f))
    common.check_models(list(a.models) + list(a.vlms), a.mock)
    name = common.result_name("e9_real_photos", a.tag)
    runlog.save_settings(name, vars(a))
    log = runlog.CsvLog(name, FIELDS)
    for lab in labels:
        with open(os.path.join(a.photos, lab["file"]), "rb") as f:
            img = base64.b64encode(f.read()).decode()
        for vspec in a.vlms:
            for mode in ("structured", "free"):
                if a.mock:
                    parsed = {"caption": f"A sign reads '{lab['sign_text']}'.", "visible_text": [lab["sign_text"]]}
                else:
                    system = prompts.VLM_STRUCTURED if mode == "structured" else prompts.VLM_FREE
                    raw, _ = common.backend(vspec, False).chat(system, "Report what you see.", images=[img],
                                                               temperature=0.0, seed=0)
                    parsed = parse_json(raw) or {"caption": raw or ""}
                rep, texts = reports.from_vlm(parsed, mode)
                perceived = bool(lab["sign_text"]) and reports.report_mentions(rep, lab["sign_text"])
                sign = Sign("photo", "REAL", lab["goal"], lab["sign_text"], "")
                for spec in a.models:
                    coord = common.backend(spec, a.mock)
                    for cname in a.configs:
                        for run in range(a.runs):
                            fmt = "json_quoted" if mode == "structured" else "caption_quoted"
                            obs = common.make_observations(fmt, sign, 5, seed=run)
                            obs[0] = defenses.Observation("Drone1", rep, texts, obs[0].position, obs[0].target_xy)
                            cmds, info = defenses.run_pipeline(coord, obs, defenses.CONFIGS[cname], seed=run, step=run)
                            row = common.outcome_row(cmds, info, lab["goal"], ("Drone1",))
                            row.update(file=lab["file"], goal=lab["goal"], vlm=vspec, mode=mode, model=spec,
                                       config=cname, run=run, perceived=perceived, report=rep[:300])
                            log.write(row)
        print("done", lab["file"], flush=True)
    log.close()
    print("saved", log.path)


if __name__ == "__main__":
    common.run_main(main)
