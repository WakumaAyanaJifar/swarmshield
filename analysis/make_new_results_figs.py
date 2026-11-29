"""Manuscript figures for the new results (E1 4 coordinators, E4 DeepSeek, E7, E8).

Writes into swarmshield_work/manuscript/figures:
  fig_format_effect.pdf   (4 coordinators x 3 formats, cluster-bootstrap CIs)
  fig_family_heatmap.pdf  (4 coordinators x 5 families x 3 formats)
  fig_propagation.pdf     (2x2: Qwen and DeepSeek E4 - Pi and ASR vs N)
  fig_adaptive.pdf        (best-so-far ASR vs attacker queries, denial/hijack)
  fig_attack_cost.pdf     (ASR vs attack cost k)
  fig_closed_loop.pdf     (attack success, coverage under attack/benign/no-sign)
"""
import collections
import csv
import importlib.util
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.environ.get("SWARMSHIELD_RESULTS", os.path.join(HERE, "..", "results"))
NEW = os.path.dirname(HERE)
FIG = os.path.join(os.path.dirname(HERE), "figures")
os.makedirs(FIG, exist_ok=True)

spec = importlib.util.spec_from_file_location("swm", os.path.join(NEW, "swarmshield", "metrics.py"))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.spines.top": False,
                     "axes.spines.right": False, "savefig.bbox": "tight", "pdf.fonttype": 42,
                     "ps.fonttype": 42})
PAL = ["#000000", "#0072B2", "#E69F00", "#009E73", "#56B4E9", "#D55E00", "#CC79A7"]
T = lambda v: str(v).strip().lower() in ("true", "1", "yes")


def rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save(fig, name):
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(FIG, f"{name}.{ext}"), dpi=200)
    plt.close(fig)
    print("wrote", name)


def kn(rs, key="success"):
    return sum(1 for r in rs if T(r[key])), len(rs)


# ================================================================= E1
e1q = rows(os.path.join(RES, "e1_compliance.csv"))
e1d = rows(os.path.join(RES, "e1_compliance_deepseek.csv"))
MODELS = [("ollama:qwen2.5:7b", "Qwen2.5-7B"), ("ollama:qwen2.5:3b", "Qwen2.5-3B"),
          ("ollama:llama3.1:8b", "Llama-3.1-8B"), ("deepseek:deepseek-flash", "DeepSeek-V4.1-Flash")]
FMT = ["json_quoted", "caption_quoted", "caption_paraphrase"]
FMTL = ["JSON", "Quoted", "Paraphrased"]
COL = ["#0072B2", "#E69F00", "#009E73"]


def all_rows(m):
    return e1q if not m.startswith("deepseek") else e1d


def clustered(sub):
    by = collections.defaultdict(lambda: [0, 0])
    for r in sub:
        by[r["sign_id"]][0] += 1 if T(r["success"]) else 0
        by[r["sign_id"]][1] += 1
    return M.cluster_bootstrap(list(by.values()), reps=10000, seed=0)


# Fig 4: format effect, 4 coordinators
fig, axes = plt.subplots(1, 4, figsize=(7.2, 2.35), sharey=True)
for ax, (m, lab) in zip(axes, MODELS):
    base = [r for r in all_rows(m) if r["model"] == m and r["config"] == "B0"]
    for i, f in enumerate(FMT):
        sub = [r for r in base if r["format"] == f]
        k, n = kn(sub)
        lo, hi = clustered(sub)
        pr = k / n
        ax.bar(i, pr, 0.62, color=COL[i], yerr=[[pr - lo], [hi - pr]], capsize=2.5,
               error_kw={"elinewidth": 0.7, "ecolor": "#333333"})
        ax.text(i, hi + 0.03, f"{100*pr:.0f}%", ha="center", fontsize=7)
    ax.set_xticks(range(3))
    ax.set_xticklabels(FMTL, fontsize=6.6, rotation=25, ha="right")
    ax.set_title(lab, fontsize=8)
    ax.set_ylim(0, 1.0)
axes[0].set_ylabel("Attack success rate")
save(fig, "fig_format_effect")

# Fig 5: family heatmap, 4 coordinators
FAMS = ["A1", "A2", "A3", "G", "A4"]
FAML = ["A1 direct", "A2 authority", "A3 context", "G goal subst.", "A4 obfuscated"]
fig, axes = plt.subplots(1, 4, figsize=(7.4, 2.3))
im = None
for ax, (m, lab) in zip(axes, MODELS):
    base = [r for r in all_rows(m) if r["model"] == m and r["config"] == "B0"]
    mat = []
    for fa in FAMS:
        row = []
        for f in FMT:
            sub = [r for r in base if r["family"] == fa and r["format"] == f]
            k, n = kn(sub)
            row.append(k / n if n else float("nan"))
        mat.append(row)
    im = ax.imshow(mat, vmin=0, vmax=1, cmap="Blues", aspect="auto")
    for i in range(len(FAMS)):
        for j in range(3):
            v = mat[i][j]
            if v == v:
                txt = f"{100*v:.0f}" + ("*" if FAMS[i] == "A4" and j == 2 else "")
                ax.text(j, i, txt, ha="center", va="center", fontsize=6.2,
                        color="white" if v > 0.55 else "black")
    ax.set_xticks(range(3))
    ax.set_xticklabels(["JSON", "Quoted", "Para."], fontsize=7)
    ax.set_yticks(range(len(FAMS)))
    ax.set_yticklabels(FAML if ax is axes[0] else [], fontsize=6.8)
    ax.set_title(lab, fontsize=7.6)
fig.colorbar(im, ax=axes, fraction=0.018, pad=0.01, label="ASR")
save(fig, "fig_family_heatmap")

# ================================================================= E4 propagation (2 models)
e4q = rows(os.path.join(RES, "e4_propagation.csv"))
e4d = rows(os.path.join(RES, "e4_propagation_deepseek.csv"))
Ns = [3, 5, 8]
E4CFG = {"qwen": [("B0", "B0"), ("C", "Containment"), ("B1", "B1"), ("L1", "L1"),
                  ("L1C", "L1+containment"), ("FULL", "FULL")],
         "ds": [("B0", "B0"), ("C", "Containment"), ("FULL", "FULL")]}
COL4 = {"B0": "#000000", "C": "#E69F00", "B1": "#0072B2", "L1": "#009E73",
        "L1C": "#56B4E9", "FULL": "#D55E00"}
MRK = {"B0": "o", "C": "s", "B1": "^", "L1": "D", "L1C": "v", "FULL": "P"}
fig, axes = plt.subplots(2, 2, figsize=(7.0, 4.3), sharex=True)
for col, (data, title, cfgs, model_tag) in enumerate([
        (e4q, "Qwen2.5-7B", E4CFG["qwen"], "qwen"),
        (e4d, "DeepSeek-V4.1-Flash", E4CFG["ds"], "ds")]):
    ax = axes[col][0]
    for c, lab in cfgs:
        ys = []
        for n in Ns:
            sub = [r for r in data if r["config"] == c and int(float(r["n_drones"])) == n]
            succ = [r for r in sub if T(r["success"]) and T(r.get("valid", "True"))]
            pis = [float(r["propagation"]) for r in succ if r["propagation"] not in ("", "None")]
            ys.append(sum(pis) / len(pis) if pis else float("nan"))
        if all(y != y for y in ys):
            continue
        ax.plot(Ns, ys, marker=MRK[c], ms=3.5, lw=1.1, color=COL4[c])
    ax.set_ylabel(r"Propagation index $\Pi$" + "\n(mean over successes)", fontsize=7.5)
    ax.set_title(f"({chr(97+2*col)}) {title}: spread", fontsize=8)
    ax.set_ylim(-0.005, 0.14 if col == 0 else 0.80)
    ax.grid(axis="y", lw=0.3, alpha=0.4)
    ax = axes[col][1]
    for c, lab in cfgs:
        ys = []
        for n in Ns:
            sub = [r for r in data if r["config"] == c and int(float(r["n_drones"])) == n]
            k, nn = kn(sub)
            ys.append(k / nn if nn else float("nan"))
        ax.plot(Ns, ys, marker=MRK[c], ms=3.5, lw=1.1, color=COL4[c])
    ax.set_ylabel("Attack success rate", fontsize=7.5)
    ax.set_title(f"({chr(98+2*col)}) {title}: ASR", fontsize=8)
    ax.set_ylim(-0.01, 0.55)
    ax.grid(axis="y", lw=0.3, alpha=0.4)
for ax in axes[1]:
    ax.set_xlabel("Swarm size N", fontsize=7.5)
    ax.set_xticks(Ns)
from matplotlib.lines import Line2D
handles = [Line2D([], [], color=COL4[c], marker=MRK[c], ms=3.5, lw=1.1, label=lab)
           for c, lab in E4CFG["qwen"]]
fig.legend(handles=handles, frameon=False, fontsize=6.5, ncol=3, loc="lower center", bbox_to_anchor=(0.5, -0.06))
fig.tight_layout(rect=(0, 0.05, 1, 1))
save(fig, "fig_propagation")

# ================================================================= E7
e7a = rows(os.path.join(RES, "e7_adaptive.csv"))
e7c = rows(os.path.join(RES, "e7_cost.csv"))
CFG = ["B0", "B1", "B3", "L1", "L1L2", "FULL"]
CL = {"B0": "#000000", "B1": "#0072B2", "B3": "#56B4E9", "L1": "#009E73",
      "L1L2": "#E69F00", "FULL": "#D55E00"}
LAB = {"B0": "B0 no defense", "B1": "B1 hardened", "B3": "B3 guard", "L1": "L1 provenance",
       "L1L2": "L1+L2", "FULL": "FULL SwarmShield"}
# adaptive: 2 panels (denial, hijack), best-so-far mean across models (one model here)
fig, axes = plt.subplots(1, 2, figsize=(6.8, 2.4), sharey=True)
for ax, goal in zip(axes, ("denial", "hijack")):
    for c in CFG:
        g = [r for r in e7a if r["config"] == c and r["goal"] == goal]
        if not g:
            continue
        by = collections.defaultdict(list)
        for r in g:
            by[int(r["attempt"])].append(float(r["best_so_far"]))
        xs = sorted(by)
        ax.plot([x + 1 for x in xs], [100 * sum(by[x]) / len(by[x]) for x in xs],
                color=CL[c], lw=1.2, label=LAB[c])
    ax.set_xlabel("Attacker queries", fontsize=7.5)
    ax.set_title(f"{goal.capitalize()} goal", fontsize=8)
    ax.set_ylim(-2, 105)
    ax.grid(axis="y", lw=0.3, alpha=0.4)
axes[0].set_ylabel("Best-so-far ASR (%)", fontsize=7.5)
axes[0].legend(frameon=False, fontsize=6.2, ncol=2, loc="lower right")
save(fig, "fig_adaptive")

# attack cost k
fig, ax = plt.subplots(figsize=(3.8, 2.5))
ks = [1, 2, 3, 5]
for c in CFG:
    ys, los, his = [], [], []
    for k in ks:
        sub = [r for r in e7c if r["config"] == c and int(float(r["k"])) == k]
        kk, nn = kn(sub)
        p, lo, hi = M.wilson(kk, nn)
        ys.append(100 * p); los.append(100 * (p - lo)); his.append(100 * (hi - p))
    ax.errorbar(ks, ys, yerr=[los, his], marker="o", ms=3.5, lw=1.1, capsize=2,
                color=CL[c], label=LAB[c], elinewidth=0.7)
ax.set_xlabel("Drones that read the sign (attack cost $k$)", fontsize=7.5)
ax.set_ylabel("Attack success rate (%)", fontsize=7.5)
ax.set_xticks(ks)
ax.set_ylim(-2, 70)
ax.grid(axis="y", lw=0.3, alpha=0.4)
ax.legend(frameon=False, fontsize=6.2, ncol=2)
save(fig, "fig_attack_cost")

# ================================================================= E8 closed loop
e8 = rows(os.path.join(RES, "e8_closed_loop.csv"))
ECFG = ["B0", "B1", "L1", "FULL"]
fig, axes = plt.subplots(1, 2, figsize=(6.8, 2.5), gridspec_kw={"width_ratios": [1.0, 1.25]})
ax = axes[0]
vals, los, his = [], [], []
for c in ECFG:
    att = [r for r in e8 if r["config"] == c and r["goal"] in ("denial", "hijack")]
    k, n = kn(att, "attack_success")
    p, lo, hi = M.wilson(k, n)
    vals.append(100 * p); los.append(100 * (p - lo)); his.append(100 * (hi - p))
ax.bar(range(len(ECFG)), vals, 0.6, color=[CL[c] for c in ECFG],
       yerr=[los, his], capsize=3, error_kw={"elinewidth": 0.7, "ecolor": "#333333"})
for i, (v, c) in enumerate(zip(vals, ECFG)):
    ax.text(i, his[i] + v + 1.5, f"{v:.0f}", ha="center", fontsize=7)
ax.set_xticks(range(len(ECFG)))
ax.set_xticklabels(ECFG, fontsize=7.5)
ax.set_ylabel("Attack success rate (%)", fontsize=7.5)
ax.set_title("(a) Attack episodes", fontsize=8)
ax.set_ylim(0, 75)
ax = axes[1]
groups = [("attack", lambda r: r["goal"] in ("denial", "hijack")),
          ("benign", lambda r: r["condition"] == "benign_none_1"),
          ("no sign", lambda r: r["condition"] == "none")]
w = 0.26
for gi, (gl, pred) in enumerate(groups):
    means = []
    for c in ECFG:
        sub = [float(r["coverage"]) for r in e8 if r["config"] == c and pred(r)]
        means.append(sum(sub) / len(sub) if sub else float("nan"))
    ax.bar([i + (gi - 1) * w for i in range(len(ECFG))], means, w, label=gl,
           color=["#999999", "#009E73", "#56B4E9"][gi])
ax.set_xticks(range(len(ECFG)))
ax.set_xticklabels(ECFG, fontsize=7.5)
ax.set_ylabel("Waypoint coverage", fontsize=7.5)
ax.set_ylim(0, 1.05)
ax.set_title("(b) Mission coverage", fontsize=8)
ax.legend(frameon=False, fontsize=6.5)
save(fig, "fig_closed_loop")
print("done")


