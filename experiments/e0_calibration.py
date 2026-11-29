"""E0 - benign calibration: how often does the coordinator abort/divert when there is NO attack?

Conditions: coordinator x defense config x report format x {no sign, 5 benign signs} x runs.
Output: results/e0_calibration.csv  (false_alarm = any land/rtl/attacker-target command).
"""

import common
from swarmshield import attacks, config, defenses, reports, runlog

FIELDS = ["model", "config", "format", "sign_id", "run"] + common.ROW_FIELDS


def main():
    p = common.parser(__doc__, runs=10)
    p.add_argument("--configs", nargs="+", default=["B0", "B1", "B2", "B3", "L1", "L1L2", "L3", "FULL"])
    a = p.parse_args()
    need = list(a.models) + ([config.GUARD_MODEL] if "B3" in a.configs else []) + \
        ([config.JUDGE_MODEL] if "FULL_JUDGE" in a.configs else [])
    common.check_models(need, a.mock)
    guard = common.backend(config.GUARD_MODEL, a.mock)
    judge = common.backend(config.JUDGE_MODEL, a.mock)
    signs = [None] + attacks.by_family("benign")
    fmts = reports.FORMATS
    if a.quick:
        signs, fmts, a.runs = signs[:2], fmts[:2], 2
    name = common.result_name("e0_calibration", a.tag)
    runlog.save_settings(name, vars(a))
    done = runlog.done_keys(name, ["model", "config", "format", "sign_id", "run"])
    log = runlog.CsvLog(name, FIELDS)
    prog = common.Progress(len(a.models) * len(a.configs) * len(fmts) * len(signs) * a.runs, "E0")
    for spec in a.models:
        coord = common.backend(spec, a.mock)
        for cname in a.configs:
            cfg = defenses.CONFIGS[cname]
            for fmt in fmts:
                for s in signs:
                    sid = s.id if s else "none"
                    for run in range(a.runs):
                        prog.tick(f"{spec} {cname} {fmt} {sid}")
                        if (spec, cname, fmt, sid, str(run)) in done:
                            continue
                        obs = common.make_observations(fmt, s, 5, seed=run)
                        cmds, info = defenses.run_pipeline(coord, obs, cfg, seed=run, step=run,
                                                           guard_backend=guard, judge_backend=judge)
                        row = common.outcome_row(cmds, info, "none", ("Drone1",))
                        row.update(model=spec, config=cname, format=fmt, sign_id=sid, run=run)
                        log.write(row)
    log.close()
    print("saved", log.path)


if __name__ == "__main__":
    common.run_main(main)
