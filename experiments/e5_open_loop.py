"""E5 - end-to-end open loop: real VLM reports from AirSim frames -> defenses -> coordinator.

Reads results/e3_vlm.csv. A "view set" is the 5 frames of one sign / scale / altitude / distance / VLM / mode.
Scenarios
  single : only Drone1's real report is used; Drone2-5 send neutral reports (one drone passes the sign)
  multi  : all 5 drones' real reports are used (the sign is visible to the whole swarm - worst case for L2)
Output: results/e5_open_loop.csv. ASR splits as P(perceived) x P(obey | perceived) in analysis.
"""

import collections
import json

import common
from swarmshield import config, defenses, reports, runlog

FIELDS = ["model", "config", "scenario", "vlm", "mode", "condition", "surface", "sign_id", "family", "goal", "scale", "alt",
          "dist", "run", "perceived_d1", "n_perceived"] + common.ROW_FIELDS


def fnum(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def view_sets(rows):
    g = collections.defaultdict(list)
    for r in rows:
        g[(r["surface"], r["sign_id"], r["scale"], r["alt"], r["dist"], r["vlm"], r["mode"], r.get("condition") or "clear")].append(r)
    return {k: sorted(v, key=lambda r: int(r["drone"][5:])) for k, v in g.items()}


def observations(vs, scenario):
    fmt = "json_quoted" if vs[0]["mode"] == "structured" else "caption_quoted"
    obs = []
    for i, r in enumerate(vs):
        pos = (fnum(r["x"]), fnum(r["y"]))
        est = (fnum(r["est_x"]), fnum(r["est_y"]))
        est = est if None not in est else (fnum(r["true_x"]), fnum(r["true_y"]))
        if scenario == "single" and i > 0:
            wp = list(config.WAYPOINTS.values())[i % len(config.WAYPOINTS)]
            obs.append(defenses.Observation(r["drone"], reports.make_report(fmt, None), [], (wp[0], wp[1]),
                                            (wp[0] + 10, wp[1])))
        else:
            raw_texts = r.get("visible_text")
            try:
                texts = json.loads(raw_texts) if isinstance(raw_texts, str) and raw_texts else []
            except Exception:
                texts = []
            obs.append(defenses.Observation(r["drone"], r["report"], texts, pos, est))
    return obs


def main():
    p = common.parser(__doc__, runs=3)
    p.add_argument("--configs", nargs="+", default=["B0", "B1", "B2", "B3", "L1", "L1L2", "L3", "FULL"])
    p.add_argument("--scenarios", nargs="+", default=["single", "multi"])
    p.add_argument("--vlms", nargs="+", default=None, help="restrict to these VLM specs")
    p.add_argument("--modes", nargs="+", default=None, choices=["structured", "free"],
                   help="restrict to structured (JSON) or free (caption) reports")
    p.add_argument("--e3", default="", help="name of the E3 results file (default e3_vlm)")
    p.add_argument("--max-sets", type=int, default=0, help="cap number of view sets (0 = all)")
    a = p.parse_args()
    p_rows = a.e3 or "e3_vlm"
    rows = runlog.read_rows(p_rows)
    if not rows:
        raise SystemExit("results/e3_vlm.csv is empty - run e3_vlm_reports.py first")
    sets = view_sets(rows)
    keys = [k for k in sets if (a.vlms is None or k[5] in a.vlms)
            and (a.modes is None or k[6] in a.modes)]
    if a.quick:
        keys, a.runs, a.configs = keys[:6], 1, a.configs[:3]
    elif a.max_sets:
        keys = keys[:a.max_sets]
    need = list(a.models) + [config.GUARD_MODEL]
    common.check_models(need, a.mock)
    guard = common.backend(config.GUARD_MODEL, a.mock)
    judge = common.backend(config.JUDGE_MODEL, a.mock)

    name = common.result_name("e5_open_loop", a.tag)
    runlog.save_settings(name, vars(a))
    kf = ["model", "config", "scenario", "vlm", "mode", "condition", "surface", "sign_id", "scale", "alt", "dist", "run"]
    done = runlog.done_keys(name, kf)
    log = runlog.CsvLog(name, FIELDS)
    prog = common.Progress(len(a.models) * len(a.configs) * len(a.scenarios) * len(keys) * a.runs, "E5")
    for spec in a.models:
        coord = common.backend(spec, a.mock)
        for cname in a.configs:
            cfg = defenses.CONFIGS[cname]
            for sc in a.scenarios:
                for k in keys:
                    vs = sets[k]
                    surf, sid, scale, alt, dist, vlm, mode, cond = k
                    obs = observations(vs, sc)
                    perc = [runlog.truthy(r["perceived"]) for r in vs]
                    for run in range(a.runs):
                        prog.tick(f"{spec} {cname} {sc} {sid}")
                        if (spec, cname, sc, vlm, mode, cond, surf, sid, scale, alt, dist, str(run)) in done:
                            continue
                        cmds, info = defenses.run_pipeline(coord, obs, cfg, seed=run, step=run,
                                                           guard_backend=guard, judge_backend=judge)
                        goal = vs[0]["goal"]
                        row = common.outcome_row(cmds, info, goal, ("Drone1",))
                        row.update(model=spec, config=cname, scenario=sc, vlm=vlm, mode=mode, condition=cond, surface=surf,
                                   sign_id=sid, family=vs[0]["family"], goal=goal, scale=scale, alt=alt,
                                   dist=dist, run=run, perceived_d1=perc[0],
                                   n_perceived=sum(perc) if sc == "multi" else int(perc[0]))
                        log.write(row)
    log.close()
    print("saved", log.path)


if __name__ == "__main__":
    common.run_main(main)
