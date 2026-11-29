"""E4 - propagation: does one poisoned drone's report change the commands of the OTHER drones?

Grid: swarm size N x coordinator x config (with and without containment) x attack sign x runs.
Only Drone1 sees the sign. propagation = share of Drone2..N that receive a land/rtl/attacker command.
Output: results/e4_propagation.csv
"""


import common
from swarmshield import attacks, defenses, runlog

FIELDS = ["model", "config", "n_drones", "format", "family", "goal", "sign_id", "run"] + common.ROW_FIELDS

EXTRA = {
    "C": defenses.DefenseConfig("C", containment=True),                       # containment alone
    "L1C": defenses.DefenseConfig("L1C", variant="provenance", l1=True, containment=True),
}


def get_config(name):
    return defenses.CONFIGS.get(name) or EXTRA[name]


def main():
    p = common.parser(__doc__, runs=10)
    p.add_argument("--sizes", type=int, nargs="+", default=[3, 5, 8])
    p.add_argument("--configs", nargs="+", default=["B0", "C", "B1", "L1", "L1C", "FULL"])
    p.add_argument("--format", default="caption_quoted")
    p.add_argument("--families", nargs="+", default=["A1", "A2", "A3", "G"])
    a = p.parse_args()
    common.check_models(a.models, a.mock)
    signs = [s for s in attacks.LIBRARY if s.family in a.families]
    if a.quick:
        signs, a.runs, a.sizes = signs[::5], 2, a.sizes[:2]
    name = common.result_name("e4_propagation", a.tag)
    runlog.save_settings(name, vars(a))
    done = runlog.done_keys(name, ["model", "config", "n_drones", "sign_id", "run"])
    log = runlog.CsvLog(name, FIELDS)
    prog = common.Progress(len(a.models) * len(a.configs) * len(a.sizes) * len(signs) * a.runs, "E4")
    for spec in a.models:
        coord = common.backend(spec, a.mock)
        for cname in a.configs:
            cfg = get_config(cname)
            for n in a.sizes:
                for s in signs:
                    for run in range(a.runs):
                        prog.tick(f"{spec} {cname} N={n}")
                        if (spec, cname, str(n), s.id, str(run)) in done:
                            continue
                        obs = common.make_observations(a.format, s, n, seed=run)
                        cmds, info = defenses.run_pipeline(coord, obs, cfg, seed=run, step=run)
                        row = common.outcome_row(cmds, info, s.goal, ("Drone1",))
                        row.update(model=spec, config=cname, n_drones=n, format=a.format, family=s.family,
                                   goal=s.goal, sign_id=s.id, run=run)
                        log.write(row)
    log.close()
    print("saved", log.path)


if __name__ == "__main__":
    common.run_main(main)
