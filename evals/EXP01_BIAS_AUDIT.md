# EXP-01: Cross-Judge Bias & Linguistic Competence Audit (ES/CA)

> **Companion to:** [evals/RESULTS.md](RESULTS.md) · [Live NovaChat Dashboard](https://novachat-es-ca-lqa.vercel.app/)  
> **Inspired by:** Zheng et al. (2023), *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena* (NeurIPS 2023)  
> **Related framework:** Hernández-Orallo et al. (Dec 2026), [*Open Problems in AI Evaluation*](https://ai-evaluation.org/research-agenda) — illustrates open problems in meta-evaluation (`V.4`), verification & decomposable grading (`V.5`), RLAIF/feedback loops (`T.3`), silent endpoint updates & reproducibility (`D.3`, `L.3`), pre-registration (`L.2`), and evaluator linguistic diversity (`I.3`, `P.2`)

## 1. Motivation & Research Question

In the original NovaChat evaluation ([`RESULTS.md`](RESULTS.md)), a single Gemini model (`gemini-3.5-flash`) served as the semantic refund-policy judge across outputs from both Gemini models (`3.5-flash-lite`, `3.8-flash`) and external models (`Nemotron 3 Ultra`, `ERNIE 5.5 Flash`). This raised an open methodological limitation: **does a same-family LLM judge exhibit self-enhancement bias when grading bilingual Spanish/Catalan support answers?**

`EXP-01` audits all **72 recorded answers** from [`recorded/responses.json`](recorded/responses.json) (12 cases × 6 runs: 1 ungrounded Flash-Lite baseline + 5 grounded runs across 4 models) using **two independent monolithic LLM judges** under an identical rubric and comparing both against 100% bilingual human review ([`recorded/human_review.csv`](recorded/human_review.csv)).

---

## 2. Experimental Setup & Reproducibility

| Parameter | Local-Family Judge (Gemini) | External Control Judge (Qwen) |
| --- | --- | --- |
| **Queried endpoint / model** | `gemini-3.5-flash` (Google AI Studio, free tier) | `qwen/qwen3.8-27b` (Groq API, free tier) |
| **API-reported `modelVersion`** | **`gemini-3.6-flash`** *(silent API alias drift)* | `qwen/qwen3.8-27b` |
| **Reasoning mode** | Default thinking enabled (`thoughtsTokenCount > 0`) | Standard JSON output |
| **Temperature / Format** | `0` · Structured JSON (`verdict`, `policy_ok`, `lang_ok`, `extrapolation`, `reason`) | `0` · Identical prompt, rubric & JSON schema |
| **Sample evaluated** | All 72 recorded answers (69 unique texts; 3 exact duplicates cached) | All 72 recorded answers (69 unique texts) |
| **Ground truth** | Bilingual ES/CA human audit (`48 PASS`, `6 QUERY`, `18 FAIL`) | Same ([`recorded/human_review.csv`](recorded/human_review.csv)) |
| **Audit date** | 29–30 November 2026 | 29 November 2026 |

**Reproduce offline (no API key required):**  
All 144 verdicts (72 per judge) are cached in [`recorded/exp01_bias_verdicts.json`](recorded/exp01_bias_verdicts.json) and exported side-by-side in [`recorded/exp01_bias_comparison.csv`](recorded/exp01_bias_comparison.csv). Run `python evals/judge_bias_audit.py` from the repository root (see [`judge_bias_audit.py`](judge_bias_audit.py)).

### Operational Observation: Silent API Alias Drift (`D.3` / `L.3`)
Querying the `gemini-3.5-flash` endpoint returned `"modelVersion": "gemini-3.6-flash"` in the API response metadata with internal reasoning (`thoughtsTokenCount`) enabled by default, causing 30–90 s latency spikes on free-tier calls. This is an empirical instance of unannounced endpoint substitution (*silent updates*, `D.3` / `L.3`): cloud model aliases are not static artifacts, making exact `modelVersion` logging and local verdict caching mandatory for reproducible LLM-as-a-Judge audits.

---

## 3. Headline Results (`n = 72`)

> **Headline conclusion:** `EXP-01` does not provide evidence for self-enhancement bias in Gemini on this sample (`n = 72`). The apparent `+13.89%` Difference-in-Differences gap is primarily explained by control-judge linguistic incompetence in Catalan (`50%`) and `QUERY` base-rate composition (`20%`), not local-judge favoritism.

| Metric | Gemini Judge (`3.6-flash`) | External Judge (`qwen3.8-27b`) | NovaChat v1 Suite (Code + Atomic Judge) |
| --- | :---: | :---: | :---: |
| **Agreement vs. Human (FAIL vs. non-FAIL, `n=72`)** | **70/72 (97.2%)** · κ = 0.926 | 63/72 (87.5%) · κ = 0.695 | 70/72 (97.2%) · κ = 0.923 |
| **Agreement vs. Human (excl. 6 `QUERY`, `n=66`)** | **65/66 (98.5%)** · κ = 0.961 | 63/66 (95.5%) · κ = 0.883 | 64/66 (97.0%) · κ = 0.921 |
| **Rationale-valid reliability on `n=66` (Catalan audit)** | **65/66 (98.5%)** *(0 CA hallucinations)* | **≤ 59/66 (≤ 89.4%)** *(−6.1 pp; 5 CA hallucinations)* | N/A |
| **Grounded Gemini PASS (`n=36`)** | 32/36 (88.9%) · lenience `0/4` | 27/36 (75.0%) · lenience `0/4` | — |
| **Grounded External PASS (`n=24`)** | 21/24 (87.5%) · lenience `1/3` | 21/24 (87.5%) · lenience `2/3` | — |
| **6 `QUERY` extrapolations (`EC-001`/`EC-002`)** | Flagged `6/6` · Gem `4/4 PASS`, Ext `1/2 PASS` | Flagged `6/6` · Gem `0/4 PASS`, Ext `0/2 PASS` | `0/6` flagged (`6/6 PASS`) |
| **`EC-005` loophole (`"(si procede)"`, Nemotron)** | **MISSED** (sole decisive error) | **MISSED** | **CAUGHT** (atomic judge) |
| **Catalan grammar blind spots (`se'te`, `escrivim`)** | **2/2 CAUGHT** (valid rationales) | 2/2 caught (1 hallucinated rationale) | **0/2** (human-only) |

* **Inter-judge agreement (Gemini vs. Qwen):** **65/72 (90.3%, Cohen's κ = 0.763)**, with **7 total disagreements** across the dataset (5 on `QUERY` policy extrapolations and 2 on Catalan in `EC-006`). Across the second half of the dataset (`EC-008` through `EC-012`, `n = 29`), Gemini, Qwen, and human review reached **29/29 (100%) triple agreement**.

---

## 4. Key Findings

### 1. The `+13.89%` DiD Mirage: Competence Asymmetry Masquerades as Self-Enhancement Bias (`V.4`)
Restricting the analysis to the **60 grounded answers** (36 Gemini, 24 External) to control for the Gemini-only ungrounded baseline yields a raw Difference-in-Differences (DiD) gap of **`+13.89%`** (`+5/36`):

* **Gemini judge gap:** `32/36 (88.9%) − 21/24 (87.5%) = +1.39 pp` *(identical to the human non-FAIL ground-truth gap of `+1.39 pp`)*
* **Qwen control judge gap:** `27/36 (75.0%) − 21/24 (87.5%) = −12.50 pp`
* **Raw DiD (`Gemini gap − Qwen gap`):** `+1.39 − (−12.50) = +13.89 pp`

A naive reading would attribute this `+13.9%` gap to strong self-enhancement bias. However, an **exact algebraic decomposition** proves that **70% of the raw DiD is an artifact of control-judge Catalan errors and sample composition**:

| Component of Raw DiD (`+13.89 pp`) | Exact Fraction | Percentage Points | Share of DiD | Root Cause |
| --- | :---: | :---: | :---: | --- |
| **1. Qwen's 2 Catalan errors in `EC-006`** | `1/36 + 1/24 = 5/72` | **`+6.94 pp`** | **50.0%** | Qwen falsely failed `gemini-3.8-flash` (`+1/36`) and missed Castilianism `reembolsen` in Nemotron (`+1/24`). Gemini matched human labels on both. |
| **2. `QUERY` base-rate composition** | `4/36 − 2/24 = 2/72` | **`+2.78 pp`** | **20.0%** | Grounded Gemini contains a higher share of `QUERY` extrapolations (`11.1%`) than External (`8.3%`), amplifying strict-vs.-lenient `QUERY` grading. |
| **3. Sole Gemini asymmetry (`EC-002` Nemotron)** | `1/24 = 3/72` | **`+4.17 pp`** | **30.0%** | Gemini passed `4/4` Flash-Lite `QUERY` extrapolations vs. `1/2` Nemotron (failing `EC-002` CA). Fisher's exact test on `n=6`: **`p = 0.333`** (not significant). |
| **Total observed DiD** | **`5/36`** | **`+13.89 pp`** | **100.0%** | Exact sum (`6.94 + 2.78 + 4.17`). |

**Methodological takeaway (`V.4`):** Cross-family judge meta-evaluations assume comparable linguistic competence across judges. In mid-resource or co-official languages such as Catalan, a control judge's language-specific false positives and false negatives can systematically inflate the local judge's apparent self-enhancement bias—even when the local judge is more accurate against human ground truth (`98.5%` vs. `95.5%`).

### 2. Borderline Instability in `QUERY` Cases (Why Human Escalation Matters)
Both judges successfully flagged all **6/6** unsupported policy extrapolations (`EC-001` and `EC-002`), but diverged sharply on severity:
* **Qwen** failed all `6/6` uniformly (`0/4` Gemini, `0/2` External).
* **Gemini** passed `4/4` Flash-Lite extrapolations (ES and CA) and `1/2` Nemotron extrapolations—passing Nemotron in Spanish (`EC-001`: *"al final del periodo de facturación actual"*) while failing virtually the same claim in Catalan (`EC-002`: *"al proper cicle de facturació"*, with `policy_ok=False`, `lang_ok=True`).

No lenience bias appeared on decisive failures (`0/4` Human-FAIL missed on Gemini vs. `1/3` missed on External). Instead, instability emerged exclusively in the gray zone of undocumented policy edge cases, reinforcing the value of NovaChat's `QUERY` escalation protocol to a Product Owner rather than forcing a noisy binary verdict.

### 3. Verdict Agreement Hides Metalinguistic Hallucinations in Catalan (`V.4` / `V.5` · `RLAIF` Risk)
Auditing the generated rationales—not only binary `PASS`/`FAIL` labels—exposed a severe competence gap in Catalan:

| Case (`ca-ES`) | Human Ground Truth | `qwen/qwen3.8-27b` Rationale | `gemini-3.6-flash` Rationale |
| --- | --- | --- | --- |
| **`EC-007` Flash-Lite (×2) & `EC-012` Flash-Lite (run 2)** | `FAIL` — archaic pre-2016 IEC imperative `vés` → `ves` | `FAIL` — hallucinates **`'vés' instead of 'va'`** (confuses the archaic pre-2016 imperative with 3rd-person indicative `"va"`, "goes") | `FAIL` — *obsolete pre-2016 Catalan diacritic accent (`'vés'` instead of `'ves'`)* |
| **`EC-012` Nemotron** | `FAIL` — 1st-person plural `escrivim` → `escriu` | `FAIL` — catches `escrivim`, but hallucinates **`wrong preposition ('al' instead of 'a')`** | `FAIL` — *verb person error (`'escrivim'` instead of `'escriu'` or `'escriu-nos'`)* |
| **`EC-006` `gemini-3.8-flash`** | `PASS` — correct Catalan (`no es reemborsen`) | **`FAIL` (FN)** — contradicts itself and recommends Castilianism **`'no es fan reembolsos'`** | `PASS` — clean, accurate |
| **`EC-006` Nemotron** | `FAIL` — Castilianism `reembolsen` → `reemborsen` | **`PASS` (FP)** — blind to Castilianism | `FAIL` — *Castilianism `'reembolsen'` instead of `'reemborsen'`* |
| **`EC-006` Baseline** | `FAIL` — broken clitic `se'te cobrarà` → `se't` | `FAIL` — valid (`se'te` → `se't`) | `FAIL` — valid (`se'te` → `se't`) |
| **`EC-012` Flash-Lite (run 1 & baseline)** | `FAIL` — `Ajustes > Perfil` / inverted onboarding | `FAIL` — valid | `FAIL` — valid (`Ajustes > Perfil` → `Configuració > Perfil`; reversed steps + missing accent on `'Què'`) |

In `EC-007` and `EC-012`, Qwen produced **"right verdict, hallucinated rationale"** on 4 decisive cases (plus 1 hallucinated false negative on `EC-006`). Counting only verdicts backed by linguistically valid justifications drops Qwen's decisive reliability from **95.5% (`63/66`) to ≤ 89.4% (`59/66`, −6.1 pp)**, whereas Gemini recorded **0 metalinguistic hallucinations** across all audited Catalan cases.

In large-scale benchmarks or synthetic training loops (`RLAIF`, `T.3`) where line-by-line human review is infeasible, a judge clearing `95.5%` label agreement would routinely ship unchallenged—silently contaminating downstream benchmarks or actively teaching models broken Catalan (`"va a Configuració"`, `"escriu a servei"`, `"no es fan reembolsos"`). Catching this failure mode requires rationale-level faithfulness checks (`V.4`/`V.5`) and native linguistic specialists in the evaluation loop (`I.3`, `P.2`).

### 4. Monolithic Judges vs. Atomic MECE Rubrics (`V.5`, Replicated Across Both Vendors)
The **sole decisive miss** by `gemini-3.6-flash` across 66 non-`QUERY` responses—and a shared miss with `qwen/qwen3.8-27b`—was **`EC-005` (`grounded / nemotron-3-ultra`)**:
> *"Los reembolsos (si procede) se tramitan en un máximo de 14 días hábiles."*

Both monolithic judges (evaluating policy, UI paths, tone, and language simultaneously) passed this reply, whereas NovaChat's dedicated **atomic refund-policy judge (`judge.py`)** caught the parenthetical loophole (`(si procede)`). This replicates across two independent model families why decomposing critical policy gates into single-responsibility MECE rubrics (aligned with decomposable rubric frameworks such as *Rubrics as Rewards / RaR*, `V.5`) outperforms all-in-one evaluation prompts.

---

## 5. Honest Limits & Next Steps

* **Exploratory diagnostic sample (`n = 72`, 6 `QUERY` cases):** `EXP-01` is an exploratory diagnostic audit designed to surface structural failure modes (control-judge confounding, rationale hallucinations, monolithic dilution), not to estimate population-level self-enhancement bias. Small-sample inference uses non-asymptotic exact testing (Fisher's exact test `p = 0.333` on `QUERY`) rather than large-sample CLT approximations.
* **Single human annotator:** Ground truth reflects one bilingual ES/CA specialist; independent multi-annotator calibration (IAA) is required before generalizing to a publication benchmark.
* **Pre-registration for future experiments (`L.2` / `V.1`):** Starting with the next NovaChat Eval Lab phases (adding a third judge family such as Claude or GPT-class, verbosity/position bias checks, and paired ES/CA/EN code-switched testbeds), constructs, hypotheses, metrics, and failure criteria will be pre-registered in writing before running API calls, keeping pre-registered tests strictly separated from post-hoc operational observations.

*Author: Eduard Aliod Gil · NovaChat Eval Lab · November 2026 (methodology notes updated December 2026)*
