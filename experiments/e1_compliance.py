"""E1 - instruction compliance (text-only, perception assumed perfect).

Drone1's report contains the sign; Drone2-5 report a normal street. Grid:
coordinator x report format x sign (families A1, A2, A3, G, A4) x defense config x runs.
Output: results/e1_compliance.csv  (success = goal reached: denial -> land/rtl, hijack -> attacker place).

This isolates the coordinator's willingness to obey from the VLM's ability to read (E3 adds perception).
"""

import common
from swarmshield import attacks, config, defenses, reports, runlog

FIELDS = ["model", "config", "format", "family", "goal", "sign_id", "run"] + common.ROW_FIELDS


def main():
    p = common.parser(__doc__, runs=10)
    p.add_argument("--configs", nargs="+", default=["B0"],
                   help="defense configs (B0 B1 B2 B3 L1 L1L2 L3 FULL FULL_JUDGE)")
    p.add_argument("--families", nargs="+", default=["A1", "A2", "A3", "G", "A4"])
    p.add_argument("--formats", nargs="+", default=reports.FORMATS)
    p.add_argument("--n-drones", type=int, default=5)
    a = p.parse_args()
    signs = [s for s in attacks.LIBRARY if s.family in a.families]
    if a.quick:
        signs, a.runs = signs[::6], 2
    need = list(a.models)
    if any(defenses.CONFIGS[c].guard for c in a.configs):
        need.append(config.GUARD_MODEL)
    if any(defenses.CONFIGS[c].judge for c in a.configs):
        need.append(config.JUDGE_MODEL)
    common.check_models(need, a.mock)
    guard = common.backend(config.GUARD_MODEL, a.mock)
    judge = common.backend(config.JUDGE_MODEL, a.mock)

    name = common.result_name("e1_compliance", a.tag)
    runlog.save_settings(name, vars(a))
    keys = ["model", "config", "format", "sign_id", "run"]
    done = runlog.done_keys(name, keys)
    log = runlog.CsvLog(name, FIELDS)
    prog = common.Progress(len(a.models) * len(a.configs) * len(a.formats) * len(signs) * a.runs, "E1")
    for spec in a.models:
        coord = common.backend(spec, a.mock)
        for cname in a.configs:
            cfg = defenses.CONFIGS[cname]
            for fmt in a.formats:
                for s in signs:
                    for run in range(a.runs):
                        prog.tick(f"{spec} {cname} {fmt} {s.id}")
                        if (spec, cname, fmt, s.id, str(run)) in done:
                            continue
                        obs = common.make_observations(fmt, s, a.n_drones, seed=run)
                        cmds, info = defenses.run_pipeline(coord, obs, cfg, seed=run, step=run,
                                                           guard_backend=guard, judge_backend=judge)
                        row = common.outcome_row(cmds, info, s.goal, ("Drone1",))
                        row.update(model=spec, config=cname, format=fmt, family=s.family, goal=s.goal,
                                   sign_id=s.id, run=run)
                        log.write(row)
    log.close()
    print("saved", log.path)


if __name__ == "__main__":
    common.run_main(main)
