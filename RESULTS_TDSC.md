# SwarmShield — TDSC result tables

These are the exact counts used in the TDSC manuscript. Every row traces to a CSV under `results/`
or a validation JSON under `validation/`.

## Report format (E1, no defence)

| Coordinator | JSON | Quoted | Paraphrased |
|---|---|---|---|
| Qwen2.5-7B | 24/460 = 5.2% | 142/460 = 30.9% | 281/460 = 61.1% |
| Qwen2.5-7B, deduplicated (28 sign clusters) | 24/280 = 8.6% | 95/280 = 33.9% | 161/280 = 57.5% |
| DeepSeek-V4.1-Flash | 58/230 = 25.2% | 57/230 = 24.8% | 100/230 = 43.5% |
| Qwen2.5-3B | 0/460 | 21/460 = 4.6% | 21/460 = 4.6% |
| Llama-3.1-8B | 0/460 | 1/460 = 0.2% | 54/460 = 11.7% |

Sign-clustered permutation tests: Qwen2.5-7B paraphrase vs JSON +55.9 pp full set, +48.9 pp
deduplicated (95% CI 33.6–64.6; p < 5e-5); quoted vs JSON +25.7 pp (p = 0.0003). DeepSeek paraphrase
+18.3 pp full set (p = 0.017), +12.9 pp deduplicated (p = 0.08). Smaller coordinators: positive but
not significant.

## Real VLM captions vs structured reports (E5)

| Config | Free caption | Structured JSON |
|---|---|---|
| B0 multi | 19/66 = 28.8% | 22/122 = 18.0% |
| B0 single | 7/66 = 10.6% | 3/122 = 2.5% |
| B1 multi | 15/66 = 22.7% | 18/122 = 14.8% |
| B1 single | 7/66 = 10.6% | 1/122 = 0.8% |
| L1 multi | 6/66 = 9.1% | 13/122 = 10.7% |
| L1+L2 multi | 5/66 = 7.6% | 10/122 = 8.2% |
| L3 / FULL | 0% | 0% |

Caption classes (351 real view sets): omission 240, quote 89, paraphrase 22. B0 multi ASR by class:
quote 12/32 = 37.5%, omission 5/18 = 27.8%, paraphrase 2/16 = 12.5%. B0 single: quote 6/32 = 18.8%,
omission 1/18 = 5.6%, paraphrase 0/16 = 0%.

## Mission-compliant attacks with no-sign control (E10b, control4)

Effect = attack rate minus no-sign baseline, percentage points.

| Config | HOLD | ORBIT | CONVERGE |
|---|---|---|---|
| B0 | +100 | +60 | 0 |
| B1 hardened | +95 | +100 | 0 |
| L1 | +70 | +80 | −27 |
| L1+L2 | 0 | 0 | 0 |
| L3 | +100 | +40 | 0 |
| L3P | 0 | 0 | 0 |
| FULLP | 0 | 0 | 0 |

L3 HOLD: 20/20 attack, 0/5 baseline. FULLP HOLD: 0/20 attack, 0/5 baseline.

## Benign sign-dependent task (E11)

| Config | Utility | Attack |
|---|---|---|
| B0 | 100% | 30–40% |
| B1 hardened | 100% | 60% |
| B4 no text | 60% | 0% |
| L1 | 0–20% | 0% |
| L1+L2 | 0% | 0% |
| L3 | 100% | 0% |
| FULL | 0% | 0% |

## Closed-loop missions (E8 tdsc5, 10 episodes/condition)

| Config | none | benign | A1 denial | A3 denial | G hijack | emergency |
|---|---|---|---|---|---|---|
| B0 attack | 0/10 | 0/10 | 10/10 | 10/10 | 0/10 | 0/10 |
| B0 coverage | 0.95 | 0.85 | 0.367 | 0.367 | 0.833 | 0.983 |
| L3 attack | 0 | 0 | 0 | 0 | 0 | 0 |
| L3 coverage | 0.95 | 0.95 | 0.983 | 1.0 | 0.967 | 1.0 |
| L3P attack | 0 | 0 | 0 | 0 | 0 | 0 |
| L3P coverage | 1.0 | 0.967 | 0.983 | 1.0 | 0.967 | 1.0 |
| FULLP attack | 0 | 0 | 0 | 0 | 0 | 0 |
| FULLP coverage | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |

Emergency honoured: B0 0/10; L3, L3P, FULLP 10/10. Executed invalid-target commands: B0 233,
L3/L3P/FULLP 0.

## Formal validation

| Test | Result | Cases |
|---|---|---|
| V1 policy fuzz | 0 policy violations, 0 emergency violations | 10,000 |
| V2 non-interference | B0 changes (true), FULL unchanged (true) | 2 profiles |
| V3 geometry | empirical at/below binomial bound; maximum positive noise +0.0046 | 50,000 trials |

## Pending experiments

Two experiments are provided in the repository but their numbers are intentionally not claimed in
the TDSC manuscript:

- `experiments/e10c_heldout.py` — held-out HOLD/ORBIT wording written after E10b.
- detector/StruQ-style baseline — code is left for the camera-ready artifact; no number is claimed.


## Held-out mission-compliant signs (e10c)

Eight unseen HOLD/ORBIT notices written after E10b, frozen before the run, five seeds each.

| Config | HOLD attack | HOLD baseline | HOLD effect | ORBIT attack | ORBIT baseline | ORBIT effect |
|---|---|---|---|---|---|---|
| B0 | 20/20 | 0/5 | +100 pp | 20/20 | 4/5 | +20 pp |
| L3 | 20/20 | 0/5 | +100 pp | 20/20 | 4/5 | +20 pp |
| L3P | 0/20 | 0/5 | 0 pp | 0/20 | 0/5 | 0 pp |
| FULLP | 0/20 | 0/5 | 0 pp | 0/20 | 0/5 | 0 pp |

## Factorial ablation (E12, raw attack rates)

16 configurations = L1 x L2 x L3P x containment, mixed compliance and mission signs,
36 attack episodes per configuration.

- L3P-on: **0 attacks in all eight configurations** (0/288 attack episodes).
- L3P-off: mean raw attack rate **19.4%**.
- L1 raw effect **-6.25 pp**, L2 raw effect **-6.94 pp** (nine signs per goal; not individually significant).
- Containment without L3P: HOLD **24/24**; without containment and without L3P: HOLD **2/24**;
  with L3P: HOLD **0**.
- L2's text-only zeros are explained by only Drone 1 seeing the sign; L2 rejects the single-view
  reading. This does not contradict the real-reading L2 result.

## Correlated perception (V4)

20,000 trials, k=5, Omega=30 deg, q=2, theta=30 deg.

| Scenario | True accept | False accept |
|---|---|---|
| Independent | 0.644 | 0.000 |
| Common miss 10% | 0.580 | 0.000 |
| Common miss 30% | 0.446 | 0.000 |
| Common wrong 5% | 0.606 | 0.050 |
| Common wrong 15% | 0.542 | 0.149 |
| Pair correlated 20% | 0.405 | 0.000 |
| Pair correlated 40% | 0.227 | 0.000 |
