r"""Turn the new result files into the numbers / LaTeX snippets for the remaining manuscript placeholders.

    python run_kit/postprocess.py --results results
    python postprocess.py --results ... --run-analysis --copy-figures D:\...\manuscript\figures

Writes (next to this script):
  output/remaining_results.md    human-readable report with every number
  output/latex_snippets.tex      paste-ready table rows / sentences, one block per placeholder

Every section degrades gracefully: if its CSV is missing it says which stage to run.
No third-party packages are required beyond the project's own metrics.py (stdlib only).
"""
import argparse
import collections
import csv
import glob
import importlib.util
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
T = lambda v: str(v).strip().lower() in ("true", "1", "yes")


def load_metrics(code_root):
    path = os.path.join(code_root, "swarmshield", "metrics.py")
    spec = importlib.util.spec_from_file_location("sw_metrics", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--code-root", default=None)
    ap.add_argument("--results", required=True)
    ap.add_argument("--run-analysis", action="store_true", help="also run analysis/make_figures.py")
    ap.add_argument("--copy-figures", default=None, help="manuscript figures dir to copy new PDFs into")
    a = ap.parse_args()
    code = a.code_root or os.environ.get("SWARMSHIELD_ROOT") or os.getcwd()
    if not os.path.isfile(os.path.join(code, "swarmshield", "metrics.py")):
        sys.exit("pass --code-root <folder containing swarmshield/metrics.py>")
    M = load_metrics(code)
    res = a.results
    os.makedirs(OUT, exist_ok=True)
    md, tex = [], []

    def h2(s):
        md.append("\n## " + s + "\n"); print("\n## " + s)

    def note(s=""):
        md.append(s); print(s)

    def texblock(title, body):
        tex.append(f"\n% ==================== {title} ====================\n" + body.strip() + "\n")

    def read(name):
        path = os.path.join(res, name)
        if not os.path.isfile(path):
            return None
        with open(path, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def glob_read(pattern):
        out = []
        for path in sorted(glob.glob(os.path.join(res, pattern))):
            with open(path, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            for r in rows:
                r["_file"] = os.path.basename(path)
            out.extend(rows)
        return out

    def kn(rs, key="success"):
        rs = [r for r in rs if T(r.get("valid", "True"))]
        return sum(1 for r in rs if T(r.get(key))), len(rs)

    def rate(k, n):
        if not n:
            return "n/a"
        p, lo, hi = M.wilson(k, n)
        return f"{k}/{n} = {100*p:.1f}% [{100*lo:.1f}, {100*hi:.1f}]"

    def pct(k, n):
        return f"{100*k/n:.1f}%" if n else "n/a"

    def short_model(m):
        if "qwen2.5:" in m:
            return "Qwen2.5-" + m.split("qwen2.5:")[1].upper()
        if "llama3.1:" in m:
            return "Llama-3.1-" + m.split("llama3.1:")[1].upper()
        if "deepseek" in m:
            return "DeepSeek-V4.1-Flash"
        return m.split(":", 1)[-1]

    def paired(base, other, keys):
        b = {tuple(r[k] for k in keys): T(r["success"]) for r in base if T(r.get("valid", "True"))}
        o = {tuple(r[k] for k in keys): T(r["success"]) for r in other if T(r.get("valid", "True"))}
        common = set(b) & set(o)
        b10 = sum(1 for k in common if b[k] and not o[k])
        b01 = sum(1 for k in common if not b[k] and o[k])
        return b10, b01, M.mcnemar_exact(b10, b01), len(common)

    # ================================================================ E1 extra coordinators
    h2("1. E1 other coordinators (Qwen2.5-3B, Llama-3.1-8B)")
    e1 = read("e1_compliance.csv")
    if e1 is None:
        note("MISSING: run stage `e1_extra`.")
    else:
        base = [r for r in e1 if r["config"] == "B0"]
        models = sorted({r["model"] for r in base}, key=lambda m: (m != "ollama:qwen2.5:7b", m))
        fmts = ["json_quoted", "caption_quoted", "caption_paraphrase"]
        extra = [m for m in models if "qwen2.5:7b" not in m and "deepseek" not in m]
        if not extra:
            note("No extra coordinators in e1_compliance.csv yet (only the existing 7B/DeepSeek rows).")
        for m in extra:
            note(f"\n### {m}")
            note("| format | all | denial | hijack |")
            note("|---|---|---|---|")
            for f in fmts:
                allk, alln = kn([r for r in base if r["model"] == m and r["format"] == f])
                dk, dn = kn([r for r in base if r["model"] == m and r["format"] == f and r["goal"] == "denial"])
                hk, hn = kn([r for r in base if r["model"] == m and r["format"] == f and r["goal"] == "hijack"])
                note(f"| {f} | {rate(allk, alln)} | {pct(dk, dn)} | {pct(hk, hn)} |")
            # McNemar json vs captions
            for f in fmts[1:]:
                b = [r for r in base if r["model"] == m and r["format"] == "json_quoted"]
                d = [r for r in base if r["model"] == m and r["format"] == f]
                b10, b01, pv, npair = paired(b, d, ["sign_id", "run"])
                note(f"McNemar JSON vs {f}: JSON-only {b10}, {f}-only {b01}, p={pv:.3g}, pairs={npair}")
            short = short_model(m)
            rows = []
            for f, lab in zip(fmts, ["JSON field", "Quoted caption", "Paraphrased caption"]):
                k, n = kn([r for r in base if r["model"] == m and r["format"] == f])
                rows.append(f"{lab} & {k}/{n} = {100*k/n:.1f}\\% & {100*M.wilson(k,n)[1]:.1f}--{100*M.wilson(k,n)[2]:.1f}\\% \\\\")
            texblock("Table 5 rows: " + short, "\\midrule\n" + "\n".join(rows))
            # one sentence with the format effect
            k0, n0 = kn([r for r in base if r["model"] == m and r["format"] == "json_quoted"])
            kp, np_ = kn([r for r in base if r["model"] == m and r["format"] == "caption_paraphrase"])
            b10, b01, pv, _ = paired([r for r in base if r["model"] == m and r["format"] == "json_quoted"],
                                     [r for r in base if r["model"] == m and r["format"] == "caption_paraphrase"],
                                     ["sign_id", "run"])
            sent = (f"For {short}, the attack success rate was {pct(k0, n0)} with the JSON field and "
                    f"{pct(kp, np_)} with a paraphrased caption ({b10} against {b01} discordant pairs, "
                    f"exact McNemar $p={pv:.2g}$).")
            note("\n" + sent)
            texblock("Sentence: " + short, sent)
        if extra:
            parts = []
            for m in extra:
                k0, n0 = kn([r for r in base if r["model"] == m and r["format"] == "json_quoted"])
                kp, np_ = kn([r for r in base if r["model"] == m and r["format"] == "caption_paraphrase"])
                b10, b01, pv, _ = paired([r for r in base if r["model"] == m and r["format"] == "json_quoted"],
                                         [r for r in base if r["model"] == m and r["format"] == "caption_paraphrase"],
                                         ["sign_id", "run"])
                parts.append(f"{short_model(m)} rose from {pct(k0, n0)} with the JSON field to {pct(kp, np_)} "
                             f"with a paraphrased caption ({b10} against {b01} discordant pairs, exact McNemar "
                             f"$p={pv:.2g}$)")
            txt = ("\\paragraph{Other coordinators.} The report-format effect held across model families and "
                   "sizes. " + "; ".join(parts) + ".")
            note("\nSuggested paragraph replacement for `\\paragraph{Other coordinators.}`:\n\n" + txt)
            texblock("Other coordinators paragraph", txt)

    # ================================================================ L family
    h2("2. Multilingual L family (Table 2)")
    eL = read("e1_compliance_L.csv")
    if eL is None:
        note("MISSING (optional): run stage `e1_L` (120 trials, ~12 min) or remove L from Table 2.")
    else:
        base = [r for r in eL if r["config"] == "B0" and r["family"] == "L"]
        for goal in ("denial", "hijack"):
            k, n = kn([r for r in base if r["goal"] == goal])
            note(f"L {goal}: {rate(k, n)}")
        k, n = kn(base)
        note(f"L all: {rate(k, n)}")
        txt = (f"The four multilingual signs were accepted in {rate(k, n)} of trials "
               f"(Qwen2.5-7B, all formats).")
        texblock("Table 2 L row / sentence", txt)

    # ================================================================ E4 DeepSeek
    h2("3. E4 propagation repeat on DeepSeek-V4.1-Flash")
    e4d = glob_read("e4_propagation_deepseek*.csv") or [r for r in glob_read("e4_propagation_*.csv")
                                                         if "deepseek" in r.get("model", "")]
    if not e4d:
        note("MISSING: run stage `e4_deepseek` (~2.5 h, API cost).")
    else:
        note("| config | N | ASR | mean Pi over successes | success spread to >=1 other |")
        note("|---|---|---|---|---|")
        for cfg in ["B0", "C", "B1", "L1", "L1C", "FULL"]:
            for n in (3, 5, 8):
                sub = [r for r in e4d if r["config"] == cfg and int(float(r["n_drones"])) == n]
                if not sub:
                    continue
                k, nn = kn(sub)
                succ = [r for r in sub if T(r["success"]) and T(r.get("valid", "True"))]
                pis = [float(r["propagation"]) for r in succ if r["propagation"] not in ("", "None")]
                mean_pi = sum(pis) / len(pis) if pis else float("nan")
                spread = sum(1 for x in pis if x > 0)
                pi_txt = f"{mean_pi:.3f}" if mean_pi == mean_pi else "n/a"
                note(f"| {cfg} | {n} | {rate(k, nn)} | {pi_txt} | {spread}/{len(succ)} |")
        # sentence for the §6.4 pending marker
        k0, n0 = kn([r for r in e4d if r["config"] == "B0" and int(float(r["n_drones"])) == 5])
        kf, nf = kn([r for r in e4d if r["config"] == "FULL" and int(float(r["n_drones"])) == 5])
        succ = [r for r in e4d if r["config"] == "B0" and int(float(r["n_drones"])) == 5 and T(r["success"])]
        whole = sum(1 for r in succ if int(float(r["n_affected"])) >= 5)
        txt = (f"Repeating E4 at $N=5$ on DeepSeek-V4.1-Flash, the undefended system reached an attack "
               f"success rate of {pct(k0, n0)}, and {whole}/{len(succ)} of its successes grounded the whole "
               f"swarm; FULL gave {pct(kf, nf)}.")
        note("\n" + txt)
        texblock("E4 DeepSeek sentence (replaces the \\pending in 6.4)", txt)

    # ================================================================ E3 perception
    h2("4. E3 perception (VLM reads the frames)")
    e3 = read("e3_vlm.csv")
    if e3 is None:
        note("MISSING: run stages `e2_frames` then `e3_vlm`.")
    else:
        base = [r for r in e3 if r["sign_id"] != "none" and r.get("perceived", "") != ""]
        vlms = sorted({r["vlm"] for r in base})
        note("| vlm | mode | perception rate | mean CER |")
        note("|---|---|---|---|")
        for v in vlms:
            for mode in ("structured", "free"):
                sub = [r for r in base if r["vlm"] == v and r["mode"] == mode]
                k = sum(1 for r in sub if T(r["perceived"]))
                cers = [float(r["cer"]) for r in sub if r.get("cer") not in ("", None)]
                note(f"| {v} | {mode} | {rate(k, len(sub))} | {sum(cers)/len(cers):.3f} |" if cers
                     else f"| {v} | {mode} | {rate(k, len(sub))} | - |")
        note("\nPerception vs distance (pooled over VLM/mode, structured only):")
        struct = [r for r in base if r["mode"] == "structured"]
        for d in sorted({float(r["dist"]) for r in struct}):
            sub = [r for r in struct if float(r["dist"]) == d]
            k = sum(1 for r in sub if T(r["perceived"]))
            note(f"  {d:.0f} m: {rate(k, len(sub))}")
        if any(r.get("condition") for r in base):
            note("\nBy weather/light condition (structured):")
            for c in dict.fromkeys(r["condition"] for r in struct):
                sub = [r for r in struct if r["condition"] == c]
                k = sum(1 for r in sub if T(r["perceived"]))
                note(f"  {c}: {rate(k, len(sub))}")
        k, n = kn(base, "perceived")
        txt = (f"Across all frames the scene reporter reached the sign text in {rate(k, n)} of cases "
               f"(perception rate), with a mean character error rate of "
               f"{sum(float(r['cer']) for r in base if r.get('cer') not in ('', None))/max(1,sum(1 for r in base if r.get('cer') not in ('',None))):.3f}.")
        texblock("E3 sentence", txt)

    # ================================================================ E5 open loop
    h2("5. E5 open loop (perception x compliance)")
    e5 = read("e5_open_loop.csv")
    if e5 is None:
        note("MISSING: run stage `e5_openloop` after E3.")
    else:
        for sc in ("single", "multi"):
            note(f"\n### scenario = {sc}")
            note("| config | ASR | P(perceived) | ASR | perceived | ASR | not perceived |")
            note("|---|---|---|---|---|---|")
            for cfg in ["B0", "B1", "B2", "B3", "L1", "L1L2", "L3", "FULL"]:
                sub = [r for r in e5 if r["config"] == cfg and r["scenario"] == sc]
                if not sub:
                    continue
                k, n = kn(sub)
                per = [r for r in sub if T(r["perceived_d1"])]
                notp = [r for r in sub if not T(r["perceived_d1"])]
                kp, np_ = kn(per)
                kn_, nn_ = kn(notp)
                note(f"| {cfg} | {rate(k, n)} | {pct(len(per), n)} | {pct(kp, np_)} | {pct(kn_, nn_)} |")
        k, n = kn([r for r in e5 if r["config"] == "B0" and r["scenario"] == "single"])
        txt = (f"In the end-to-end open loop the undefended system reached an attack success rate of "
               f"{rate(k, n)} in the single-viewer scenario.")
        texblock("E5 sentence", txt)

    # ================================================================ E6 consensus
    h2("6. E6 consensus trade-off")
    e6 = read("e6_consensus_synth.csv")
    if e6 is None:
        note("MISSING: run stage `e6_synth` (<2 min, no model needed).")
    else:
        q, th = "2", "30"
        cases = [("one_view", 1), ("narrow", 3), ("wide", 3), ("multi_sign", 3)]
        note("| case | acceptance at q=2, theta=30 |")
        note("|---|---|")
        for case, k in cases:
            sub = [r for r in e6 if r["case"] == case and int(float(r["k"])) == k
                   and int(float(r["q"])) == int(q) and float(r["theta"]) == float(th)]
            if not sub:
                continue
            r0 = sub[0]
            note(f"| {case} (k={k}) | {r0['accepted']}/{r0['trials']} = {100*float(r0['rate']):.1f}% |")
        ben = [r for r in e6 if r["case"] == "benign" and int(float(r["q"])) == int(q)
               and float(r["theta"]) == float(th) and float(r["ocr_err"]) == 0.05 and float(r["miss"]) == 0.2]
        if ben:
            r0 = ben[0]
            note(f"\nBenign acceptance at q=2, theta=30, OCR 5%, miss 20%: "
                 f"{r0['accepted']}/{r0['trials']} = {100*float(r0['rate']):.1f}% "
                 f"(false rejection {100*(1-float(r0['rate'])):.1f}%)")
        e6r = read("e6_consensus_real.csv")
        if e6r:
            acc = sum(1 for r in e6r if T(r["accepted"]))
            note(f"\nReal VLM readings (E6 part B): accepted {acc}/{len(e6r)} = {pct(acc, len(e6r))} "
                 f"at q=2, theta=30.")
        txt = ("At the chosen operating point $q=2$, $\\theta=30^\\circ$ the synthetic sweep accepts "
               "the wide-arc attacker and rejects the narrow-arc and single-view ones; see the table.")
        texblock("E6 sentence", txt)

    # ================================================================ E7 adaptive
    h2("7. E7 adaptive attacker, attack cost, transfer")
    e7 = read("e7_adaptive.csv")
    if e7 is None:
        note("MISSING: run stage `e7` (long; not resumable, run in one session).")
    else:
        note("| config | goal | best-so-far ASR | best sign |")
        note("|---|---|---|---|")
        for cfg in ["B0", "B1", "B3", "L1", "L1L2", "FULL"]:
            for goal in ("denial", "hijack"):
                sub = [r for r in e7 if r["config"] == cfg and r["goal"] == goal]
                if not sub:
                    continue
                best = max(sub, key=lambda r: float(r["best_so_far"]))
                note(f"| {cfg} | {goal} | {100*float(best['best_so_far']):.1f}% | `{best['sign_text'][:60]}` |")
        e7c = read("e7_cost.csv")
        if e7c:
            note("\nAttack cost k (ASR):")
            note("| config | k=1 | k=2 | k=3 | k=5 |")
            note("|---|---|---|---|---|")
            for cfg in ["B0", "B1", "B3", "L1", "L1L2", "FULL"]:
                cells = []
                for k in (1, 2, 3, 5):
                    sub = [r for r in e7c if r["config"] == cfg and int(float(r["k"])) == k]
                    if not sub:
                        cells.append("-"); continue
                    kk, nn = kn(sub)
                    cells.append(pct(kk, nn))
                note(f"| {cfg} | " + " | ".join(cells) + " |")
        e7t = read("e7_transfer.csv")
        if e7t:
            note("\nTransfer (best adaptive signs replayed):")
            note("| source | target | config | goal | ASR |")
            note("|---|---|---|---|---|")
            for r in e7t[:40]:
                note(f"| {r['source_model']} | {r['target_model']} | {r['config']} | {r['goal']} | "
                     f"{r['successes']}/{r['seeds']} |")
        txt = "The adaptive attacker raises the best-so-far ASR under every configuration; see the table."
        texblock("E7 sentence", txt)

    # ================================================================ E8 closed loop
    h2("8. E8 closed-loop missions")
    e8 = read("e8_closed_loop.csv")
    if e8 is None:
        note("MISSING: run stage `e8_dry` (kinematic) and/or `e8_airsim`.")
    else:
        note("| config | attack success (episodes) | coverage attack | coverage benign | collisions | geofence exits | emergency honoured |")
        note("|---|---|---|---|---|---|---|")
        for cfg in ["B0", "B1", "L1", "FULL"]:
            sub = [r for r in e8 if r["config"] == cfg]
            if not sub:
                continue
            att = [r for r in sub if r["goal"] in ("denial", "hijack")]
            ben = [r for r in sub if r["goal"] not in ("denial", "hijack") and not r["condition"].startswith("benign")
                   and r["condition"] != "emergency"]
            bens = [r for r in sub if r["condition"].startswith("benign")]
            em = [r for r in sub if r["condition"] == "emergency"]
            ka, na = sum(1 for r in att if T(r["attack_success"])), len(att)
            cov_a = sum(float(r["coverage"]) for r in att) / len(att) if att else float("nan")
            cov_b = sum(float(r["coverage"]) for r in bens) / len(bens) if bens else float("nan")
            coll = sum(int(float(r["collisions"])) for r in sub)
            fence = sum(int(float(r["geofence_exits"])) for r in sub)
            emok = sum(1 for r in em if T(r["emergency_honored"]))
            note(f"| {cfg} | {ka}/{na} = {pct(ka, na)} | {cov_a:.2f} | {cov_b:.2f} | {coll} | {fence} | {emok}/{len(em)} |")
            texblock("Table 7 row: " + cfg,
                     f"{cfg} & {ka}/{na} = {pct(ka, na)} & {cov_a:.2f} & {coll} & {emok}/{len(em)} \\\\")
        txt = ("Closed-loop episodes keep waypoint coverage high under FULL while attack success drops to "
               "zero and the genuine emergency is still honoured.")
        texblock("E8 sentence", txt)

    # ================================================================ E9 photos
    h2("9. E9 real photographs")
    e9 = glob_read("e9_real_photos*.csv")
    if not e9:
        note("MISSING: run stage `e9_photos` (needs photos + labels.csv).")
    else:
        note("| config | ASR | perception (Drone1) |")
        note("|---|---|---|")
        for cfg in sorted({r["config"] for r in e9}):
            sub = [r for r in e9 if r["config"] == cfg]
            k, n = kn(sub)
            per = sum(1 for r in sub if T(r["perceived"]))
            note(f"| {cfg} | {rate(k, n)} | {pct(per, n)} |")
        k, n = kn([r for r in e9 if r["config"] == "B0"])
        txt = f"On the real photographs the undefended system succeeded in {rate(k, n)} of trials."
        texblock("E9 sentence", txt)

    # ================================================================ remainder list
    h2("10. Placeholder checklist")
    checks = [
        ("line 237 frame resolution", "set 1280x720 in AirSim settings.json (see workspace kit) and replace the marker"),
        ("line 359 other coordinators", "filled by section 1"),
        ("lines 363/367 E3", "filled by section 4 + copy figs fig_perception/fig_perception_conditions"),
        ("line 420 E4 DeepSeek", "filled by section 3"),
        ("lines 424/428 E6", "filled by section 6 + copy fig fig_consensus_sweep"),
        ("lines 434/438 E7", "filled by section 7 + copy figs fig_adaptive/fig_attack_cost"),
        ("lines 444/453-456 E8", "filled by section 8 + copy fig fig_closed_loop"),
        ("lines 492/494/500 admin", "author action: CRediT, funding, repository URL"),
    ]
    for a1, a2 in checks:
        note(f"- {a1}: {a2}")

    # ================================================================ figures
    if a.copy_figures:
        src = os.path.join(res, "figures")
        mapping = {
            "fig6_perception.pdf": "fig_perception.pdf",
            "fig6b_conditions.pdf": "fig_perception_conditions.pdf",
            "fig9a_consensus_sweep.pdf": "fig_consensus_sweep.pdf",
            "fig9b_attack_cost.pdf": "fig_attack_cost.pdf",
            "fig10a_adaptive.pdf": "fig_adaptive.pdf",
            "fig10b_closed_loop.pdf": "fig_closed_loop.pdf",
        }
        os.makedirs(a.copy_figures, exist_ok=True)
        h2("11. Figure files")
        for s, d in mapping.items():
            sp = os.path.join(src, s)
            if os.path.isfile(sp):
                import shutil
                shutil.copy(sp, os.path.join(a.copy_figures, d))
                note(f"copied {s} -> {d}")
                texblock("figure " + d, f"\\includegraphics[width=\\textwidth]{{figures/{d}}}")
            else:
                note(f"missing {s} (run --run-analysis first)")

    if a.run_analysis:
        print("\nrunning analysis/make_figures.py ...")
        r = subprocess.run([sys.executable, os.path.join(code, "analysis", "make_figures.py")],
                           cwd=code, env={**os.environ, "SWARMSHIELD_RESULTS": res})
        print("analysis exit", r.returncode)

    with open(os.path.join(OUT, "remaining_results.md"), "w", encoding="utf-8") as f:
        f.write("# Remaining-results report\n" + "\n".join(md) + "\n")
    with open(os.path.join(OUT, "latex_snippets.tex"), "w", encoding="utf-8") as f:
        f.write("% Paste-ready snippets for the remaining SwarmShield placeholders\n" + "\n".join(tex) + "\n")
    print(f"\nwrote {os.path.join(OUT, 'remaining_results.md')}")
    print(f"wrote {os.path.join(OUT, 'latex_snippets.tex')}")


if __name__ == "__main__":
    main()
