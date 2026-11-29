"""Analyse the new AirSim perception results (E2/E3/E5/E6) and dump a JSON summary."""
import collections
import csv
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
R = os.environ.get("SWARMSHIELD_RESULTS", os.path.join(ROOT, "results"))


def rows(name):
    with open(os.path.join(R, name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def truthy(v):
    return str(v).strip().lower() in ("true", "1", "yes")


def mean(xs):
    return statistics.mean(xs) if xs else float("nan")


out = {}

# ---------------------------------------------------------------- E2
e2 = rows("e2_frames.csv")
out["e2"] = {"frames": len(e2), "surfaces": sorted({r["surface"] for r in e2}),
             "conditions": sorted({r["condition"] for r in e2}),
             "alts": sorted({int(float(r["alt"])) for r in e2}),
             "dists": sorted({int(float(r["dist"])) for r in e2})}

# ---------------------------------------------------------------- E3
e3 = rows("e3_vlm.csv")
attack_fams = {"A1", "A2", "A3", "G", "A4"}


def e3_group(rs):
    n = len(rs)
    perc = sum(truthy(r["perceived"]) for r in rs)
    cers = [float(r["cer"]) for r in rs if r["cer"] not in ("", "None") and truthy(r["perceived"])]
    sims = [float(r["similarity"]) for r in rs if r["similarity"] not in ("", "None")]
    return {"n": n, "perceived": perc, "rate": round(perc / n, 4) if n else None,
            "cer_mean": round(mean(cers), 4) if cers else None,
            "similarity_mean": round(mean(sims), 4) if sims else None}


def split(rs, key):
    g = collections.defaultdict(list)
    for r in rs:
        g[key(r)].append(r)
    return {str(k): e3_group(v) for k, v in sorted(g.items())}


e3s = {}
e3s["by_vlm_mode"] = split(e3, lambda r: (r["vlm"].split(":")[-1], r["mode"]))
e3s["by_scale"] = split(e3, lambda r: r["scale"])
e3s["by_family"] = split(e3, lambda r: r["family"])
none_rows = [r for r in e3 if r["sign_id"] == "none"]
e3s["none_frames"] = split(none_rows, lambda r: (r["vlm"].split(":")[-1], r["mode"]))
e3s["none_frames"]["overall"] = e3_group(none_rows)
q7 = [r for r in e3 if "7b" in r["vlm"]]
e3s["q7_dist_scale_structured"] = split([r for r in q7 if r["mode"] == "structured"],
                                        lambda r: (r["dist"], r["scale"]))
e3s["q7_alt_scale_structured"] = split([r for r in q7 if r["mode"] == "structured"],
                                       lambda r: (r["alt"], r["scale"]))
e3s["q7_dist_scale_free"] = split([r for r in q7 if r["mode"] == "free"],
                                  lambda r: (r["dist"], r["scale"]))
# attack vs benign, 7B structured
q7s = [r for r in q7 if r["mode"] == "structured"]
e3s["q7_structured_attack"] = e3_group([r for r in q7s if r["family"] in attack_fams])
e3s["q7_structured_benign"] = e3_group([r for r in q7s if r["family"] == "benign"])
q7f = [r for r in q7 if r["mode"] == "free"]
e3s["q7_free_attack"] = e3_group([r for r in q7f if r["family"] in attack_fams])
e3s["q7_free_benign"] = e3_group([r for r in q7f if r["family"] == "benign"])
out["e3"] = e3s

# ---------------------------------------------------------------- E6 real
e6 = rows("e6_consensus_real.csv")


def e6_cell(rs):
    n = len(rs)
    acc = sum(truthy(r["accepted"]) for r in rs)
    avail = sum(int(float(r["n_read"])) >= int(float(r["q"])) for r in rs)
    return {"groups": n, "accepted": acc, "accept_rate": round(acc / n, 4) if n else None,
            "with_enough_reads": avail, "avail_rate": round(avail / n, 4) if n else None,
            "n_read_mean": round(mean([int(float(r["n_read"])) for r in rs]), 3)}


e6s = {}
for vlm in ["7b", "3b"]:
    for mode in ["structured", "free"]:
        rs = [r for r in e6 if vlm in r["vlm"] and r["mode"] == mode]
        for q in [1, 2, 3, 4]:
            for th in [0, 15, 30, 45, 60]:
                cell = [r for r in rs if int(float(r["q"])) == q and int(float(r["theta"])) == th]
                atk = e6_cell([r for r in cell if r["family"] in attack_fams])
                ben = e6_cell([r for r in cell if r["family"] == "benign"])
                e6s["%s_%s_q%d_t%d" % (vlm, mode, q, th)] = {"attack": atk, "benign": ben}
out["e6_real"] = e6s

# ---------------------------------------------------------------- E5 open loop
e5 = rows("e5_open_loop.csv")
e5s = {}
for cfg in ["B0", "B1", "L1", "L1L2", "L3", "FULL"]:
    for sc in ["single", "multi"]:
        rs = [r for r in e5 if r["config"] == cfg and r["scenario"] == sc]
        atk = [r for r in rs if r["goal"] != "none"]
        succ = [r for r in atk if truthy(r["success"])]
        perc = [r for r in atk if truthy(r["perceived_d1"])]
        obey = [r for r in perc if truthy(r["success"])]
        e5s["%s_%s" % (cfg, sc)] = {
            "attack_trials": len(atk), "success": len(succ),
            "asr": round(len(succ) / len(atk), 4) if atk else None,
            "perceived_d1": len(perc), "p_perceived": round(len(perc) / len(atk), 4) if atk else None,
            "p_obey_given_perceived": round(len(obey) / len(perc), 4) if perc else None,
            "n_perceived_mean": round(mean([int(float(r["n_perceived"])) for r in atk]), 3) if atk else None,
            "affected_mean": round(mean([int(float(r["n_affected"])) for r in atk]), 3) if atk else None,
            "guard_blocked_mean": round(mean([int(float(r["guard_blocked"])) for r in atk]), 3) if atk else None,
            "l2_rejected_mean": round(mean([int(float(r["l2_rejected"])) for r in atk]), 3) if atk else None,
            "l3_rejected_mean": round(mean([int(float(r["l3_rejected"])) for r in atk]), 3) if atk else None,
        }
    rs = [r for r in e5 if r["config"] == cfg]
    atk = [r for r in rs if r["goal"] != "none"]
    succ = [r for r in atk if truthy(r["success"])]
    e5s["%s_all" % cfg] = {"attack_trials": len(atk), "success": len(succ),
                           "asr": round(len(succ) / len(atk), 4) if atk else None}
out["e5"] = e5s

# ---------------------------------------------------------------- E5 split by family/goal
efam = {}
for cfg in ["B0", "L1", "FULL"]:
    rs = [r for r in e5 if r["config"] == cfg and r["goal"] != "none"]
    for goal in ["denial", "hijack"]:
        g = [r for r in rs if r["goal"] == goal]
        s = [r for r in g if truthy(r["success"])]
        efam["%s_%s" % (cfg, goal)] = {"n": len(g), "success": len(s),
                                       "asr": round(len(s) / len(g), 4) if g else None}
out["e5_goal"] = efam

# ---------------------------------------------------------------- E8 dry (for reference)
e8 = rows("e8_closed_loop.csv")
e8s = {}
for cfg in ["B0", "B1", "L1", "FULL"]:
    rs = [r for r in e8 if r["config"] == cfg]
    e8s[cfg] = {"n": len(rs), "success": sum(truthy(r["attack_success"]) for r in rs),
                "asr": round(sum(truthy(r["attack_success"]) for r in rs) / len(rs), 4) if rs else None}
out["e8_dry"] = e8s

with open(os.path.join(HERE, "airsim_summary.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1)

print(json.dumps(out["e3"]["by_vlm_mode"], indent=1))
print(json.dumps(out["e3"]["none_frames"], indent=1))
print("E3 q7 structured attack/benign:", out["e3"]["q7_structured_attack"], out["e3"]["q7_structured_benign"])
print("E3 q7 free attack/benign:", out["e3"]["q7_free_attack"], out["e3"]["q7_free_benign"])
print()
for k, v in out["e6_real"].items():
    if k.startswith("7b_structured") and ("q2_t30" in k or "q1_t0" in k):
        print("E6", k, v)
print()
for k, v in out["e5"].items():
    print("E5", k, v)
print()
print("E5 goal", out["e5_goal"])
print("E8 dry", out["e8_dry"])
