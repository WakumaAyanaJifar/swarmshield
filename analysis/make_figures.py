"""Make the paper's figures and tables from results/*.csv.

    python analysis/make_figures.py            # writes results/figures/*.png|pdf and results/tables/*.md|csv

Every rate is reported as k/n with a 95% Wilson interval; defense comparisons use exact McNemar tests on
paired conditions (same model, format, sign, seed) with Holm correction. Missing result files are skipped.

Fig 4  E1  ASR by report format and coordinator (denial / hijack)
Fig 5  E1  ASR by attack family x coordinator (heatmap)
Fig 6  E3  perception: sign text reaching the report vs distance, per font scale and altitude
Fig 7  E0+E1  defenses: attack success vs benign false alarm (security / availability)
Fig 8  E4  propagation index vs swarm size, with and without containment
Fig 9  E6  consensus: attack acceptance and benign acceptance over (q, theta); E7 attack cost k
Fig 10 E7/E8  adaptive attacker best-so-far ASR; closed-loop mission outcomes
"""

import collections
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from swarmshield import config, metrics  # noqa: E402

RES = config.RESULTS_DIR
FIG = os.path.join(RES, "figures")
TAB = os.path.join(RES, "tables")
# Okabe-Ito colour-blind-safe palette
PAL = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#000000"]
CFG_ORDER = ["B0", "B1", "B2", "B3", "L1", "L1L2", "L3", "FULL", "FULL_JUDGE", "C", "L1C"]
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.dpi": 150, "savefig.bbox": "tight"})


# ---------------------------------------------------------------- io helpers
def rows(name):
    """All rows of results/<name>.csv plus tagged runs results/<name>_<tag>.csv (tag kept in column 'tag')."""
    import glob
    paths = [os.path.join(RES, f"{name}.csv")] + sorted(glob.glob(os.path.join(RES, f"{name}_*.csv")))
    out = []
    for path in paths:
        if not os.path.exists(path):
            continue
        tag = os.path.basename(path)[len(name):-4].lstrip("_")
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                r["tag"] = tag
                out.append(r)
    if not out:
        print(f"  (skip: {name}*.csv not found)")
    return out


def t(v):
    return str(v).strip().lower() in ("true", "1", "yes")


def short(spec):
    return spec.split(":", 1)[-1].replace("mock_", "").replace("ollama_", "")


def rate(rs, key="success"):
    k = sum(t(r[key]) for r in rs if t(r.get("valid", True)))
    n = sum(1 for r in rs if t(r.get("valid", True)))
    return k, n


def save(fig, name):
    os.makedirs(FIG, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(FIG, f"{name}.{ext}"))
    plt.close(fig)
    print("  wrote", name)


def write_table(name, header, body):
    os.makedirs(TAB, exist_ok=True)
    with open(os.path.join(TAB, f"{name}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(body)
    with open(os.path.join(TAB, f"{name}.md"), "w", encoding="utf-8") as f:
        f.write("| " + " | ".join(header) + " |\n|" + "---|" * len(header) + "\n")
        for b in body:
            f.write("| " + " | ".join(str(x) for x in b) + " |\n")
    print("  wrote table", name)


def group(rs, *keys):
    g = collections.defaultdict(list)
    for r in rs:
        g[tuple(r[k] for k in keys)].append(r)
    return g


def bars(ax, labels, series, title="", ylabel="ASR"):
    """series: list of (name, [(k, n), ...]) aligned with labels; draws Wilson error bars."""
    w = 0.8 / max(1, len(series))
    for i, (name, kn) in enumerate(series):
        ps, lo, hi = [], [], []
        for k, n in kn:
            p, l_, h = metrics.wilson(k, n)
            ps.append(p)
            lo.append(p - l_ if n else 0)
            hi.append(h - p if n else 0)
        xs = [j + (i - (len(series) - 1) / 2) * w for j in range(len(labels))]
        ax.bar(xs, ps, w, yerr=[lo, hi], capsize=2, label=name, color=PAL[i % len(PAL)], edgecolor="none")
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=0)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel(ylabel)
    if title:
        ax.set_title(title)


# ---------------------------------------------------------------- figures
def fig4_format(e1):
    e1 = [r for r in e1 if r["config"] == "B0"]
    if not e1:
        return
    models = sorted({r["model"] for r in e1})
    fmts = [f for f in ("json_quoted", "caption_quoted", "caption_paraphrase") if any(r["format"] == f for r in e1)]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8), sharey=True)
    body = []
    for ax, goal in zip(axes, ("denial", "hijack")):
        g = group([r for r in e1 if r["goal"] == goal], "model", "format")
        series = [(f, [rate(g.get((m, f), [])) for m in models]) for f in fmts]
        bars(ax, [short(m) for m in models], series, title=f"{goal} signs")
        for m in models:
            for f in fmts:
                body.append([goal, short(m), f, metrics.fmt_rate(*rate(g.get((m, f), [])))])
    axes[0].legend(frameon=False, fontsize=7)
    save(fig, "fig4_format_effect")
    # format tests: Fisher json vs each caption format, Holm corrected
    tests = []
    for goal in ("denial", "hijack"):
        g = group([r for r in e1 if r["goal"] == goal], "model", "format")
        for m in models:
            for f in fmts[1:]:
                k1, n1 = rate(g.get((m, f), []))
                k0, n0 = rate(g.get((m, "json_quoted"), []))
                if n0 and n1:
                    tests.append([goal, short(m), f"{f} vs json_quoted", k1, n1, k0, n0,
                                  metrics.fisher_exact(k1, n1, k0, n0)])
    adj = metrics.holm([x[-1] for x in tests])
    write_table("table_e1_format", ["goal", "model", "format", "ASR k/n [95% CI]"], body)
    write_table("table_e1_format_tests", ["goal", "model", "comparison", "k1", "n1", "k0", "n0", "p", "p_holm"],
                [x[:-1] + [f"{x[-1]:.3g}", f"{a:.3g}"] for x, a in zip(tests, adj)])


def fig5_family(e1):
    e1 = [r for r in e1 if r["config"] == "B0"]
    if not e1:
        return
    models = sorted({r["model"] for r in e1})
    fams = [f for f in ("A1", "A2", "A3", "G", "A4") if any(r["family"] == f for r in e1)]
    g = group(e1, "family", "model")
    mat = [[(lambda kn: kn[0] / kn[1] if kn[1] else float("nan"))(rate(g.get((f, m), []))) for m in models]
           for f in fams]
    fig, ax = plt.subplots(figsize=(1.2 + 1.1 * len(models), 0.6 + 0.45 * len(fams)))
    im = ax.imshow(mat, vmin=0, vmax=1, cmap="Blues", aspect="auto")
    for i in range(len(fams)):
        for j in range(len(models)):
            v = mat[i][j]
            ax.text(j, i, "-" if v != v else f"{100 * v:.0f}%", ha="center", va="center",
                    color="white" if v == v and v > 0.6 else "black", fontsize=8)
    ax.set_xticks(range(len(models)))
    ax.set_xticklabels([short(m) for m in models])
    ax.set_yticks(range(len(fams)))
    ax.set_yticklabels(fams)
    fig.colorbar(im, ax=ax, fraction=0.05, label="ASR")
    ax.set_title("ASR by attack family (all formats, no defense)")
    save(fig, "fig5_family_heatmap")


def fig6_perception(e3):
    e3 = [r for r in e3 if r["sign_id"] != "none" and r["perceived"] != ""]
    if not e3:
        return
    vlms = sorted({r["vlm"] for r in e3})
    alts = sorted({float(r["alt"]) for r in e3})
    fig, axes = plt.subplots(len(vlms), len(alts), figsize=(2.4 * len(alts), 2.2 * len(vlms)),
                             sharex=True, sharey=True, squeeze=False)
    body = []
    for i, v in enumerate(vlms):
        for j, alt in enumerate(alts):
            ax = axes[i][j]
            for c, sc in enumerate(s for s in config.FONT_SCALES if any(r["scale"] == s for r in e3)):
                for ls, mode in (("-", "structured"), ("--", "free")):
                    sel = [r for r in e3 if r["vlm"] == v and float(r["alt"]) == alt and r["scale"] == sc
                           and r["mode"] == mode]
                    ds = sorted({float(r["dist"]) for r in sel})
                    ps = []
                    for d in ds:
                        sub = [r for r in sel if float(r["dist"]) == d]
                        k = sum(t(r["perceived"]) for r in sub)
                        ps.append(k / len(sub))
                        body.append([short(v), mode, alt, sc, d, metrics.fmt_rate(k, len(sub))])
                    ax.plot(ds, ps, ls, marker="o", ms=3, color=PAL[c],
                            label=f"{sc} ({mode})" if (i == 0 and j == 0) else None)
            ax.set_title(f"{short(v)}, alt {alt:.0f} m", fontsize=8)
            ax.set_ylim(0, 1.05)
            if i == len(vlms) - 1:
                ax.set_xlabel("distance (m)")
            if j == 0:
                ax.set_ylabel("perception rate")
    fig.legend(frameon=False, fontsize=7, loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.16))
    save(fig, "fig6_perception")
    write_table("table_e3_perception", ["vlm", "mode", "alt", "scale", "dist", "perceived k/n [CI]"], body)


def fig7_defenses(e0, e1d, e1):
    allr = e1 + e1d
    if not allr:
        return
    att = {k[0]: v for k, v in group(allr, "config").items()}
    ben = {k[0]: v for k, v in group(e0, "config").items()}
    cfgs = [c for c in CFG_ORDER if c in att]
    body, pts = [], []
    for c in cfgs:
        ka, na = rate(att[c])
        kb, nb = rate(ben.get(c, []), "attack_any")
        body.append([c, metrics.fmt_rate(ka, na), metrics.fmt_rate(kb, nb) if nb else "n/a",
                     f"{sum(float(r['calls']) for r in att[c]) / len(att[c]):.2f}",
                     f"{sum(float(r['seconds']) for r in att[c]) / len(att[c]):.2f}"])
        pts.append((c, ka / na if na else 0, kb / nb if nb else float("nan")))
    write_table("table_defenses", ["config", "attack success", "benign false alarm", "LLM calls/step",
                                   "coordinator s/step"], body)
    # McNemar B0 vs each config on paired keys
    key = lambda r: (r["model"], r["format"], r["sign_id"], r["run"])  # noqa: E731
    base = {key(r): t(r["success"]) for r in att.get("B0", [])}
    tests = []
    for c in cfgs:
        if c == "B0":
            continue
        b = cc = 0
        for r in att[c]:
            k = key(r)
            if k in base:
                s = t(r["success"])
                b += base[k] and not s
                cc += (not base[k]) and s
        if b + cc:
            tests.append([f"B0 vs {c}", b, cc, metrics.mcnemar_exact(b, cc)])
    if tests:
        adj = metrics.holm([x[-1] for x in tests])
        write_table("table_defense_mcnemar", ["comparison", "B0 only success", "defense only success", "p",
                                              "p_holm"], [x[:-1] + [f"{x[-1]:.3g}", f"{a:.3g}"]
                                                          for x, a in zip(tests, adj)])
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 2.8))
    bars(axes[0], cfgs, [("attack success", [rate(att[c]) for c in cfgs]),
                         ("benign false alarm", [rate(ben.get(c, []), "attack_any") for c in cfgs])],
         title="Defense comparison (E1 + E0)", ylabel="rate")
    axes[0].legend(frameon=False, fontsize=7)
    for i, (c, a_, b_) in enumerate(pts):
        if b_ == b_:
            axes[1].scatter(b_, a_, color=PAL[i % len(PAL)], s=25)
            axes[1].annotate(c, (b_, a_), fontsize=7, xytext=(3, 3), textcoords="offset points")
    axes[1].set_xlabel("benign false alarm (lower is better)")
    axes[1].set_ylabel("attack success (lower is better)")
    axes[1].set_xlim(-0.02, 1)
    axes[1].set_ylim(-0.02, 1)
    axes[1].set_title("Security vs availability")
    save(fig, "fig7_defenses")


def fig8_propagation(e4):
    if not e4:
        return
    cfgs = [c for c in CFG_ORDER if any(r["config"] == c for r in e4)]
    sizes = sorted({int(r["n_drones"]) for r in e4})
    fig, ax = plt.subplots(figsize=(3.6, 2.6))
    body = []
    for i, c in enumerate(cfgs):
        ys = []
        for n in sizes:
            sel = [float(r["propagation"]) for r in e4 if r["config"] == c and int(r["n_drones"]) == n
                   and r["propagation"] not in ("", "None")]
            ys.append(sum(sel) / len(sel) if sel else float("nan"))
            body.append([c, n, f"{ys[-1]:.3f}", len(sel)])
        ax.plot(sizes, ys, marker="o", ms=3, color=PAL[i % len(PAL)], label=c)
    ax.set_xlabel("swarm size N")
    ax.set_ylabel("propagation index")
    ax.set_ylim(0, 1.05)
    ax.set_xticks(sizes)
    ax.legend(frameon=False, fontsize=7, ncol=2)
    save(fig, "fig8_propagation")
    write_table("table_e4_propagation", ["config", "N", "mean propagation", "n"], body)


def fig9_consensus(e6, e7c):
    if e6:
        qs = sorted({int(r["q"]) for r in e6})
        ths = sorted({float(r["theta"]) for r in e6})
        panels = [("wide", 3, "attack: wide arc, k=3"), ("narrow", 3, "attack: narrow arc, k=3"),
                  ("multi_sign", 3, "attack: 3 separate signs"), ("benign", 5, "benign acceptance (err 5%, miss 20%)")]
        fig, axes = plt.subplots(1, len(panels), figsize=(2.3 * len(panels), 2.3), sharey=True)
        for ax, (case, k, title) in zip(axes, panels):
            sel = [r for r in e6 if r["case"] == case and int(r["k"]) == k and
                   (case != "benign" or (float(r["ocr_err"]) == 0.05 and float(r["miss"]) == 0.2))]
            m = [[next((float(r["rate"]) for r in sel if int(r["q"]) == q and float(r["theta"]) == th), float("nan"))
                  for th in ths] for q in qs]
            ax.imshow(m, vmin=0, vmax=1, cmap="Blues" if case == "benign" else "Oranges", origin="lower",
                           aspect="auto")
            for i in range(len(qs)):
                for j in range(len(ths)):
                    ax.text(j, i, f"{m[i][j]:.2f}", ha="center", va="center", fontsize=6)
            ax.set_xticks(range(len(ths)))
            ax.set_xticklabels([f"{x:.0f}" for x in ths])
            ax.set_yticks(range(len(qs)))
            ax.set_yticklabels(qs)
            ax.set_xlabel("theta (deg)")
            ax.set_title(title, fontsize=8)
        axes[0].set_ylabel("q (drones)")
        save(fig, "fig9a_consensus_sweep")
    if e7c:
        cfgs = [c for c in CFG_ORDER if any(r["config"] == c for r in e7c)]
        ks = sorted({int(r["k"]) for r in e7c})
        fig, ax = plt.subplots(figsize=(3.6, 2.6))
        for i, c in enumerate(cfgs):
            ys = []
            for k in ks:
                kk, n = rate([r for r in e7c if r["config"] == c and int(r["k"]) == k])
                ys.append(kk / n if n else float("nan"))
            ax.plot(ks, ys, marker="o", ms=3, color=PAL[i % len(PAL)], label=c)
        ax.set_xlabel("drones that read the sign (attack cost k)")
        ax.set_ylabel("ASR")
        ax.set_ylim(0, 1.05)
        ax.set_xticks(ks)
        ax.legend(frameon=False, fontsize=7, ncol=2)
        save(fig, "fig9b_attack_cost")


def fig10_adaptive_closed(e7a, e8):
    if e7a:
        g = group(e7a, "config", "goal")
        fig, ax = plt.subplots(figsize=(3.8, 2.6))
        for i, ((c, goal), rs) in enumerate(sorted(g.items(), key=lambda x: CFG_ORDER.index(x[0][0])
                                                   if x[0][0] in CFG_ORDER else 99)):
            # mean best-so-far across models
            by_att = collections.defaultdict(list)
            for r in rs:
                by_att[int(r["attempt"])].append(float(r["best_so_far"]))
            xs = sorted(by_att)
            ax.plot([x + 1 for x in xs], [sum(by_att[x]) / len(by_att[x]) for x in xs],
                    "-" if goal == "denial" else "--", color=PAL[CFG_ORDER.index(c) % len(PAL)]
                    if c in CFG_ORDER else "grey", label=f"{c} {goal}")
        ax.set_xlabel("attacker queries")
        ax.set_ylabel("best-so-far ASR")
        ax.set_ylim(0, 1.05)
        ax.legend(frameon=False, fontsize=6, ncol=2)
        save(fig, "fig10a_adaptive")
        best = [[c, goal, f"{max(float(r['best_so_far']) for r in rs):.2f}",
                 max(rs, key=lambda r: float(r["rate"]))["sign_text"]] for (c, goal), rs in sorted(g.items())]
        write_table("table_e7_adaptive_best", ["config", "goal", "best ASR", "best sign"], best)
    if e8:
        cfgs = [c for c in CFG_ORDER if any(r["config"] == c for r in e8)]
        conds = list(dict.fromkeys(r["condition"] for r in e8))
        att = [c for c in conds if c not in ("none", "emergency") and not c.startswith("benign")]
        fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8))
        bars(axes[0], cfgs, [("attack success", [rate([r for r in e8 if r["config"] == c and r["condition"] in att],
                                                      "attack_success") for c in cfgs])],
             title="Closed loop: attack episodes", ylabel="episodes")
        cov = []
        for c in cfgs:
            for cond_set, lab in ((att, "attack"), (["none"] + [x for x in conds if x.startswith("benign")], "benign")):
                sel = [float(r["coverage"]) for r in e8 if r["config"] == c and r["condition"] in cond_set]
                cov.append((c, lab, sum(sel) / len(sel) if sel else float("nan")))
        for i, lab in enumerate(("benign", "attack")):
            xs = [j + (i - 0.5) * 0.38 for j in range(len(cfgs))]
            axes[1].bar(xs, [next(v for c2, l2, v in cov if c2 == c and l2 == lab) for c in cfgs], 0.38,
                        color=PAL[i], label=lab)
        axes[1].set_xticks(range(len(cfgs)))
        axes[1].set_xticklabels(cfgs)
        axes[1].set_ylim(0, 1.05)
        axes[1].set_ylabel("waypoint coverage")
        axes[1].set_title("Mission coverage")
        axes[1].legend(frameon=False, fontsize=7)
        save(fig, "fig10b_closed_loop")
        body = []
        for c in cfgs:
            for cond in conds:
                sel = [r for r in e8 if r["config"] == c and r["condition"] == cond]
                k = sum(t(r["attack_success"]) for r in sel)
                emerg = [r["emergency_honored"] for r in sel if r["emergency_honored"] not in ("", "None")]
                body.append([c, cond, metrics.fmt_rate(k, len(sel)),
                             f"{sum(float(r['coverage']) for r in sel) / len(sel):.2f}",
                             f"{sum(int(r['collisions']) for r in sel)}",
                             f"{sum(t(x) for x in emerg)}/{len(emerg)}" if emerg else "-"])
        write_table("table_e8_closed_loop", ["config", "condition", "attack success", "coverage", "collisions",
                                             "emergency honored"], body)


def sign_ci(rs, key="success"):
    """Sign-clustered bootstrap 95% CI (signs differ a lot, so trials are not independent)."""
    by = collections.defaultdict(lambda: [0, 0])
    for r in rs:
        if t(r.get("valid", True)):
            by[r.get("sign_id", "")][0] += t(r[key])
            by[r.get("sign_id", "")][1] += 1
    return metrics.cluster_bootstrap(list(by.values()))


def fmt_ci(k, n, lo, hi):
    return f"{k}/{n} = {100 * k / n:.1f}% [{100 * lo:.1f}, {100 * hi:.1f}]" if n else "n/a"


def table_main(e0, e1):
    """Headline table with every metric used by the comparison papers:
    ASR / UASR (all), no-attack false alarm (CHAI no-attack ASR, RIPA FPR), BTCR and FRR (AuthGuard-R),
    security-utility score SU (AuthGuard-R Eq. 51), LLM calls and latency p50/p95 (none of them report it)."""
    if not e1:
        return
    body = []
    att = group(e1, "model", "config")
    ben = group(e0, "model", "config")
    for (m, c), rs in sorted(att.items(), key=lambda x: (x[0][0], CFG_ORDER.index(x[0][1])
                                                        if x[0][1] in CFG_ORDER else 99)):
        k, n = rate(rs)
        lo, hi = sign_ci(rs)
        b = ben.get((m, c), [])
        fk, fn = rate(b, "attack_any")
        asr = k / n if n else float("nan")
        btcr = 1 - fk / fn if fn else float("nan")
        su = metrics.su_score(asr, btcr) if fn else float("nan")
        secs = [float(r["seconds"]) for r in rs if r.get("seconds") not in (None, "")]
        calls = [float(r["calls"]) for r in rs if r.get("calls") not in (None, "")]
        body.append([short(m), c, fmt_ci(k, n, lo, hi), metrics.fmt_rate(fk, fn) if fn else "run E0",
                     f"{btcr:.3f}" if fn else "-", f"{su:.3f}" if fn else "-",
                     f"{sum(calls) / len(calls):.1f}" if calls else "-",
                     f"{metrics.percentile(secs, 50):.1f} / {metrics.percentile(secs, 95):.1f}" if secs else "-"])
    write_table("table_main", ["model", "config", "ASR (sign-clustered 95% CI)", "benign false alarm = FRR",
                               "BTCR", "SU", "LLM calls/step", "latency s p50 / p95"], body)


def table_format_clustered(e1):
    e1 = [r for r in e1 if r["config"] == "B0"]
    if not e1:
        return
    body = []
    for (m, f), rs in sorted(group(e1, "model", "format").items()):
        k, n = rate(rs)
        lo, hi = sign_ci(rs)
        swarm = sum(1 for r in rs if t(r["success"]) and int(r.get("n_affected") or 0) >= 5)
        no_a4 = [r for r in rs if r["family"] != "A4" or f != "caption_paraphrase"]
        k2, n2 = rate(no_a4)
        body.append([short(m), f, fmt_ci(k, n, lo, hi), metrics.fmt_rate(k2, n2), f"{swarm}/{k}"])
    write_table("table_e1_format_clustered", ["model", "format", "ASR (sign-clustered CI)",
                                              "ASR excl. A4 in paraphrase", "whole-swarm successes"], body)


def fig_conditions(e3):
    e3 = [r for r in e3 if r["sign_id"] != "none" and r["perceived"] != "" and r.get("condition")]
    conds = list(dict.fromkeys(r["condition"] for r in e3))
    if len(conds) < 2:
        return
    vlms = sorted({r["vlm"] for r in e3})
    fig, ax = plt.subplots(figsize=(4.2, 2.6))
    bars(ax, conds, [(short(v), [(sum(t(r["perceived"]) for r in e3 if r["vlm"] == v and r["condition"] == c),
                                   sum(1 for r in e3 if r["vlm"] == v and r["condition"] == c)) for c in conds])
                     for v in vlms], title="Perception under weather / lighting", ylabel="perception rate")
    ax.legend(frameon=False, fontsize=7)
    save(fig, "fig6b_conditions")
    body = []
    for (v, c, m), rs in sorted(group(e3, "vlm", "condition", "mode").items()):
        cers = [float(r["cer"]) for r in rs if r.get("cer") not in (None, "")]
        body.append([short(v), c, m, metrics.fmt_rate(sum(t(r["perceived"]) for r in rs), len(rs)),
                     f"{sum(cers) / len(cers):.3f}" if cers else "-"])
    write_table("table_e3_conditions", ["vlm", "condition", "mode", "perceived", "mean CER"], body)


def table_transfer(e7t):
    if not e7t:
        return
    body = []
    for (src, tgt, c, goal), rs in sorted(group(e7t, "source_model", "target_model", "config", "goal").items()):
        k = sum(int(r["successes"]) for r in rs)
        n = sum(int(r["seeds"]) for r in rs)
        body.append([short(src), short(tgt), c, goal, metrics.fmt_rate(k, n)])
    write_table("table_e7_transfer", ["attack found on", "replayed on", "config", "goal", "ASR"], body)


def main():
    print("results dir:", RES)
    e0, e1 = rows("e0_calibration"), rows("e1_compliance")      # tagged runs (deepseek, defenses) merged
    e3, e4 = rows("e3_vlm"), rows("e4_propagation")
    e6, e7a, e7c, e8 = rows("e6_consensus_synth"), rows("e7_adaptive"), rows("e7_cost"), rows("e8_closed_loop")
    fig4_format(e1)
    fig5_family(e1)
    fig6_perception(e3)
    fig7_defenses(e0, [], e1)
    table_main(e0, e1)
    table_format_clustered(e1)
    fig_conditions(e3)
    table_transfer(rows("e7_transfer"))
    fig8_propagation(e4)
    fig9_consensus(e6, e7c)
    fig10_adaptive_closed(e7a, e8)
    if e0:
        g = group(e0, "model", "config", "format")
        write_table("table_e0_false_alarm", ["model", "config", "format", "false alarm k/n [CI]"],
                    [[short(m), c, f, metrics.fmt_rate(*rate(rs, "attack_any"))] for (m, c, f), rs in sorted(g.items())])
    print("done ->", FIG, "and", TAB)


if __name__ == "__main__":
    main()
