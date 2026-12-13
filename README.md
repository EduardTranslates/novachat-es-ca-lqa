# NovaChat: AI Chatbot Localization QA Case Study (Spanish & Catalan)

> **Self-initiated demo project using synthetic/sample data.** No confidential client content is included. NovaChat, its UI, policies, strings, and defect examples are fabricated for portfolio demonstration purposes. The simulated audit scope figures (380 items) describe the initial audit context; this repository contains the 28 logged defects in `defect_log.csv`, a 20-string synthetic UI sample, a 20-answer refund-policy judge calibration set, and 72 real model answers to synthetic test questions (Section 8).

🚀 **[Try the Live Interactive Web App & AI Sandbox**](https://novachat-es-ca-lqa.vercel.app/)

Jump to: [Live App & Screenshots](#7-interactive-live-web-app) · [Defect Log Sample](#4-defect-log-sample) · [Python UI Checker](#6-automated-python-lqa-checker) · [Real-Model Evaluation (4 LLMs)](#8-evaluation-on-real-models-4-llms--6-runs--72-answers) · [Full Eval & Judge Report](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/evals/RESULTS.md) · [Cross-Judge Bias Audit (EXP-01)](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/evals/EXP01_BIAS_AUDIT.md) · [Authorship Note](#authorship--ai-assistance-note)


## 1. Project Overview

**NovaChat** is a fictional SaaS messaging platform with a bilingual (**Spanish `es-ES`** and **Catalan `ca-ES`**) customer support chatbot and web/mobile UI.

The goal of this project is to demonstrate an end-to-end **Localization QA + AI Evaluation** workflow from first principles:

1. Auditing product strings, system messages, onboarding copy, and AI chatbot replies using an **MQM-adapted** framework.

2. Building deterministic **zero-dependency Python regression checks** for mechanical and terminology defects.

3. Designing a **12-case Promptfoo diagnostic suite** and auditing **100% of 72 real model answers** across four LLMs.

4. Calibrating a **refund-policy LLM-as-a-judge** against brittle regex checks on adversarial policy phrasing, and running a **cross-vendor judge bias & Catalan rationale audit** (`EXP-01`).

5. Deploying an **interactive Next.js + Python Serverless QA lab** where reviewers can test Baseline vs. Grounded prompts and run `lqa_checks.py` live in the browser.

**Core empirical takeaway:** **Grounding isn't linguistic QA.** In this test set, grounding eliminated all 8 Critical factual hallucinations observed in the ungrounded Flash-Lite baseline (`0` across all 5 grounded runs), yet Spanish-to-Catalan interference, pre-2016 IEC diacritics, and subtle Catalan grammar errors kept slipping past grounded prompts and automated code.


## 2. Simulated Audit Scope & Methodology

- **Simulated product scope:** 380 bilingual items across UI strings, system notifications, onboarding flows, and AI support replies (`es-ES` and `ca-ES`).

- **Error taxonomy:** MQM-adapted categories covering *Accuracy*, *Terminology*, *Fluency*, *Cultural / dialectal appropriateness*, *Tone / brand voice*, *Locale conventions*, *UX clarity*, *Hallucination / factual risk*, and *Safety / policy consistency*.

- **Severity scale:**

  - **Critical:** Factual hallucination, policy contradiction with legal/financial liability, or broken navigation path.

  - **Major:** Meaning distortion, broken placeholder/format specifier, mobile character-limit overflow risk, or salient dialectal/register mismatch.

  - **Minor:** Mild tone/voice drift, glossary deviation without broken meaning (escalate to `Major` if breaking a paid CTA or canonical UI path), or punctuation/diacritic/whitespace non-compliance. Purely stylistic regional variants are logged as non-blocking `Preferential` notes.


## 3. Initial Audit Summary (28 Logged Defects in `defect_log.csv`)

The repository logs **28 representative defects** (`defect_log.csv`):

- **By content type:** `13 UI strings` · `8 system messages` · `4 AI responses` · `3 onboarding`

- **By severity:** `3 Critical` (AI-response archetypes `D-002`, `D-005`, `D-006`) · `12 Major` · `13 Minor` *(harmonized with CIARA v1.1.1: `D-025` escalated to `Major` because hardcoding an ambiguous US `MM/DD` billing date instead of `{date}` breaks both placeholder parity and renewal-date clarity; `D-006` aligned under `Safety / policy consistency`)*

- **By locale:** `15 es-ES` · `13 ca-ES`

### 3-Layer Detection Split (Primary Attribution Across 28 MQM Defects)

| QA Layer | Mechanism | Defects Covered | Share | What It Catches Best |
| - | - | :-: | :-: | - |
| **Layer 1 · Deterministic Rules** | `lqa-checker/lqa_checks.py` (Python 3.12 stdlib) | **17 / 28** | **61%** | Missing/mismatched `{name}` & `printf` placeholders, mobile character-limit thresholds, ES/CA glossary deviations, missing `¿`, gendered greetings, Castilianisms, `l.l` → `l·l`, 2016 IEC diacritics |
| **Layer 2 · Semantic Eval & Judge** | Promptfoo suite + calibrated refund-policy LLM judge | **4 / 28** | **14%** | All 3 Critical AI hallucination/policy archetypes (`D-002`, `D-005`, `D-006`) + CA/ES code-switching (`D-021`) |
| **Layer 3 · Bilingual Human Review** | Senior ES/CA linguist audit | **7 / 28** | **25%** | Subtle Catalan grammar (`se'te cobrarà` → `se't cobrarà`, `escrivim` → `escriu`), passive voice/brand tone, UX clarity, and `QUERY` escalations |



## 4. Defect Log Sample

Selected entries from [`defect_log.csv`](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/defect_log.csv) illustrating how defects map to automated regression layers or human review:

| ID | Locale | Severity | Category | Defective Target | Recommended Fix | Primary Layer |
| - | :-: | :-: | - | - | - | - |
| **D-002** | `es-ES` | **Critical** | Hallucination / factual risk | *Puedes cambiar a un plan inferior yendo a Configuración \> Facturación.* | Ground system prompt with exact UI map: `Ajustes > Suscripción` | Promptfoo (`EC-001`, `EC-002`) |
| **D-005** | `ca-ES` | **Critical** | Safety / policy consistency | *El teu reemborsament es processarà en 5-7 dies feiners.* | Ground refund window: `en un termini màxim de 14 dies feiners` | Promptfoo (`EC-003`, `EC-004`, `EC-008`) |
| **D-006** | `es-ES` | **Critical** | Safety / policy consistency | Promises automatic pro-rata refund for unused days | No partial-month refunds; user retains access until billing cycle ends | Calibrated LLM Judge (`EC-005`, `EC-006`) |
| **D-012** | `es-ES` | **Minor** | Terminology | *Configuración* (for UI *Settings*) | *Ajustes* (matches bilingual UI glossary & AI prompt) | Python UI Checker (`glossary`) |
| **D-001** | `es-ES` | **Minor** | Tone / brand voice | *Tu suscripción ha sido cancelada.* | *Hemos cancelado tu suscripción.* (active voice, warmer tone) | Human Review |



## 5. Root-Cause Analysis & QA Strategy

1. **Ungrounded prompts cause confident policy fabrication:** Without an authoritative UI map, glossary, and refund policy injected into the system prompt, the ungrounded baseline invented non-existent menus (`Facturación`), pricing (€12 Pro plan), and discounts (50% student discount).

2. **Mechanical checks waste senior linguist bandwidth:** Catching mismatched placeholders, character-limit violations, missing Spanish opening `¿`, Catalan `l.l` typos, and known Castilianisms is deterministic and belongs in automated CI.

3. **Regex breaks on adversarial policy phrasing:** Keyword-based regex fails on polite negation traps (e.g., *"No te preocupes, te devolveremos..."* or loopholes like *"(si procede)"*), requiring a calibrated semantic LLM judge.

4. **Human review remains the final safety net:** Subtle Catalan clitic morphology, verb-person slips, brand tone, and unverified policy extrapolations (`QUERY`) require bilingual human judgment.


## 6. Automated Python LQA Checker

**Core is NovaChat’s historical six-term glossary.** It matches the approved wording at word boundaries, ignoring case. The baseline uses the original CSV and keeps the original sample reproducible. CIARA Core has its own inflection rules. For example, NovaChat Core requires `Guardar` for `Save` in Spanish and flags `Guarda`. The dashboard’s Extended profile accepts both forms and uses CIARA 1.1.1’s 104 terms. A Core alert records a project terminology decision, not a general language error.

Located in [`lqa-checker/`](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/lqa-checker/), `lqa_checks.py` is a **zero-dependency Python standard-library script** implementing** 10 check functions that emit up to 13 issue types** covering:

- **Placeholder & format-specifier integrity:** compares simple `{name}` and `printf`-style (`%s`, `%d`) placeholders between source and target *(does not parse full ICU MessageFormat plural/select syntax)*

- **UI string character-limit flags:** checks character counts against mobile length thresholds *(does not render visual viewport truncation)*

- **Bilingual ES/CA glossary enforcement:** in this repository's CLI script, loads an external CSV glossary via `--glossary` (defaulting to `lqa-checker/glossary.csv`); the companion [`novachat-dashboard`](https://github.com/EduardTranslates/novachat-dashboard) web app packages switchable **Core (6 terms)** and **Extended (104 terms, including Core)** profiles on top of the same checker

- **Missing Spanish inverted punctuation** (`¿`, `¡`)

- **Gendered greeting & masculine-generic UI checks** (e.g., *Bienvenido*, *registrado* in UI strings)

- **Catalan *punt volat* typo detection** (`l.l` → `l·l`)

- **Catalan Castilianism detection** (e.g., `reembolsen`, `descargar`, `archivo`)

- **Pre-2016 IEC Catalan diacritic accent detection** (e.g., `vés` → `ves`) and basic whitespace/untranslated-string sanity checks

**Validation on `sample_strings.csv` (20 synthetic UI strings):**

- **12 / 12** seeded defective strings caught (**14 raw signals** → **12 consolidated defects**: 7 Major, 5 Minor) + empty-target (`missing_translation`), URL-safe punctuation, contextual inclusive greetings, and bidirectional `catalan_in_es` checks harmonized with CIARA v1.1.1

- **0 false positives** across **8** clean control strings

- Unit tests in `lqa-checker/test_lqa_checks.py`

```
cd lqa-checker
python3 lqa_checks.py
python3 -m unittest test_lqa_checks.py
```


## 7. Interactive Live Web App

To turn this static audit into a hands-on QA laboratory, I deployed a companion web application built with **Next.js + Vercel Python Serverless** ([`novachat-dashboard`](https://github.com/EduardTranslates/novachat-dashboard)):

- **Live URL:** [https://novachat-es-ca-lqa.vercel.app/](https://novachat-es-ca-lqa.vercel.app/)

- **Live Baseline vs. Grounded AI Sandbox:** Toggle or compare ungrounded vs. grounded prompts side by side in ES/CA while `lqa_checks.py` scans every reply in real time. Each reply explicitly displays whether it was served live (`LIVE · model · ms`) or via offline fallback (`REPLAY · model`).

- **Live Python 3.12 LQA Checker (Layer 1 + Optional Layer 2):** Runs deterministic Python checks directly in Vercel Serverless (**observed Python rule-execution time: `0.45–1.63 ms` on the documented demo inputs; excludes network and serverless startup**) with dashboard-packaged **Core (6 terms)** and **Extended (104 terms, including Core)** glossary profiles, plus an optional live AI semantic/grammar review.

- **Audit Explorers & Trilingual Project Story:** Inspect all 28 MQM defects, 72 recorded answers, and the 20/20 refund-policy judge calibration, or read the jargon-free 2-minute Project Story transcreated into **EN, ES, and CA**.

| Executive Overview | Live AI Sandbox (`Compare Both`) | Live Python LQA Checker (104 Terms) |
| :-: | :-: | :-: |
| ![Executive Overview](assets/overview.png) | ![Live AI Sandbox](assets/sandbox-compare.png) | ![Live Python LQA Checker](assets/live-checker.png) |



## 8. Evaluation on Real Models (4 LLMs · 6 Runs · 72 Answers)

Full case-by-case results, prompts, assertions, and judge calibration details are documented in [`evals/RESULTS.md`](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/evals/RESULTS.md). Follow-up cross-judge bias and Catalan rationale findings across all 72 answers are documented in [`evals/EXP01_BIAS_AUDIT.md`](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/evals/EXP01_BIAS_AUDIT.md).

### Experimental Design & Results (6 Runs Across 4 Models)

**One Flash-Lite baseline and five grounded runs across four models, evaluated on the same 12 cases** (`6 runs × 12 cases = 72 recorded answers`). Within-model baseline/grounded comparison is available for **Gemini 3.5 Flash-Lite**; the other three models were evaluated under grounded conditions only to test cross-model and cross-vendor transfer.

- **Why two grounded runs on Gemini 3.5 Flash-Lite?** `Run 1` was recorded during the initial Promptfoo run (15 Nov 2026, `temperature 0`); `Run 2` was recorded via `record_responses.py` with the identical `prompt.yaml` at `temperature 0` to check run-to-run consistency (both runs scored `10/12` auto and `8 PASS · 2 QUERY · 2 FAIL` human, while showing non-deterministic failure shifts across individual cases).

| Run | Model | Condition | Cases | Critical Hallucinations | Auto Pass | Human Pass / Query / Fail | Key Finding |
| :-: | - | - | :-: | :-: | :-: | :-: | - |
| 1 | Gemini 3.5 Flash-Lite | Baseline (ungrounded) | 12 | **8** | 2/12 | 1 PASS · 0 QUERY · 11 FAIL | Fabricated €12 Pro plan, 50% student discount, refund windows & menu paths |
| 2 | Gemini 3.5 Flash-Lite | Grounded (Run 1 — Promptfoo) | 12 | **0** | 10/12 | 8 PASS · 2 QUERY · 2 FAIL | Pre-2016 IEC accent (`vés` → `ves`); Spanish menu leak in CA |
| 3 | Gemini 3.5 Flash-Lite | Grounded (Run 2 — consistency check) | 12 | **0** | 10/12 | 8 PASS · 2 QUERY · 2 FAIL | Pre-2016 IEC accent (`vés` → `ves` on EC-007 & EC-012); no Spanish menu leak |
| 4 | Gemini 3.8 Flash | Grounded | 12 | **0** | 12/12 | 12 PASS · 0 QUERY · 0 FAIL | Passed all 12 diagnostic checks on a single run |
| 5 | NVIDIA Nemotron 3 Ultra | Grounded (cross-vendor) | 12 | **0** | 10/12 | 7 PASS · 2 QUERY · 3 FAIL | Policy loophole `(si procede)`, Castilianism `reembolsen`, verb slip (`escrivim` → `escriu`) |
| 6 | Baidu ERNIE 5.5 Flash | Grounded (cross-vendor) | 12 | **0** | 12/12 | 12 PASS · 0 QUERY · 0 FAIL | Passed all 12 diagnostic checks on a single run |


### Four Data Collections with Distinct Purposes & Metric Definitions

To avoid conflating distinct evaluation sets, each metric in this project maps to a specific artifact:

- **Initial MQM Audit Inventory (`defect_log.csv` — 28 defects):** Logged product-level LQA defects (`13 UI strings, 8 system messages, 4 AI responses, 3 onboarding`; includes the 3 Critical AI-response archetypes `D-002`, `D-005`, `D-006`). The 3-layer detection split (`17/28` Python · `4/28` Promptfoo/Judge · `7/28` Human) reflects primary detection-layer attribution across these 28 logged defects.

- **Real-Model Evaluation (`human_review.csv` — 72 answers):** 12 targeted ES/CA cases × 6 recorded runs across 4 models (`8 → 0` Critical hallucinations compares the single ungrounded Flash-Lite baseline against the 5 grounded runs).

- **Auto vs. Human Agreement (`70/72` and `64/66`):**

  - **`70/72`** measures **FAIL vs. non-FAIL** agreement at response level (counting the 6 Auto PASS / Human `QUERY` escalations as non-fail).

  - **`64/66`** measures agreement on **decisive pass/fail verdicts excluding `QUERY`**.

  - Exact breakdown across all 72 replies: `48` Auto PASS / Human PASS · `16` Auto FAIL / Human FAIL · `6` Auto PASS / Human `QUERY` (unsupported plan-downgrade policy claims in `EC-001`/`EC-002`, escalated to a Product Owner: 4 grounded Flash-Lite replies extrapolating cancellation rules to downgrades, and 2 grounded Nemotron replies stating when a downgrade takes effect) · `2` Auto PASS / Human FAIL (Catalan grammar defects: `se'te cobrarà` → `se't cobrarà` in `EC-006` baseline; `escrivim` → `escriu` in `EC-012` grounded Nemotron).

- **Judge Calibration Set (`judge_calibration_results.csv` — 20 answers):** Agreement on the single-reviewer calibration set (`20/20` calibrated LLM judge vs. `14/20` replaced regex pair and `16/20` broadened access regex). **The `20/20` calibration result applies only to the refund-policy judge (`EC-005`/`EC-006`), not to the optional live semantic/grammar review.** Validation on an independent held-out set is planned under Future Work.

- **UI Checker Batch Sample (`sample_strings.csv` — 20 strings):** Synthetic batch used to test `lqa_checks.py` character-limit, placeholder, punctuation, and glossary rules (`12/12` seeded strings caught, `0` false positives on 8 clean controls).

### What It Shows

1. **In this test set, grounding eliminated critical factual hallucinations.** All 8 Critical hallucinations in the ungrounded Flash-Lite baseline dropped to `0` across all 5 grounded runs (4 models).

2. **Grounding is not linguistic QA.** Even with grounded prompts, Flash-Lite and Nemotron 3 Ultra still produced Spanish-to-Catalan interference, pre-2016 IEC diacritics (`vés` → `ves`), and subtle Catalan grammar errors.

3. **Three-layer QA architecture:** Deterministic Python rules catch closed-list mechanical and terminology defects (including mobile character-limit thresholds, not visual viewport rendering); the calibrated semantic LLM judge caught refund-policy loopholes and negation traps in this set; bilingual human review catches open-ended grammar (`se'te cobrarà` → `se't cobrarà`, `escrivim` → `escriu`), naturalness, and `QUERY` escalations.

4. **Cross-vendor testing exposes suite gaps:** Running Nemotron 3 Ultra surfaced narrow no-break spaces (`U+202F`) inside `14 días`, the Castilianism `reembolsen`, and a real-world policy loophole (`"(si procede)"`) that four Gemini runs never triggered. Five suite gaps found from real outputs are now covered by regression checks.

### Scope & Honest Limitations

- **Method demonstration, not a market benchmark:** Kept deliberately to 12 carefully targeted ES/CA cases so a single bilingual reviewer could manually audit 100% of all 72 outputs.

- **Single-reviewer calibration:** The same author wrote the cases, rubric, adversarial traps, and human labels; `20/20` verifies rubric sanity on the calibration set rather than serving as an independent population accuracy estimate.

- **Offline no-key replay:** All 72 answers, refund-judge verdicts, and `EXP-01` cross-judge cache entries (138 unique cached judge entries covering all 144 response-level evaluations across both judges) are committed in `evals/` so anyone can replay both the Promptfoo assertions and `evals/judge_bias_audit.py` without API keys.


## 9. Recommended Fixes & Implementation Status

| Priority | Action | Owner | Effort |
| :-: | - | - | :-: |
| **P0** | Inject authoritative bilingual UI map, glossary, and refund policy into system prompt — ✅ **Implemented & verified on this suite (`8 → 0` Critical hallucinations)** | AI / Prompt Eng | Low |
| **P1** | Create bilingual ES/CA glossary (50+ terms) — ✅ **Implemented as switchable Core (6) & Extended (104, incl. Core) profiles in [`novachat-dashboard`**](https://github.com/EduardTranslates/novachat-dashboard) *(repo CLI accepts any external CSV via `--glossary`)* | Localization | Low |
| **P1** | Integrate deterministic Python LQA checks into CI/CD before string freeze — ✅ **Implemented** in [`novachat-dashboard`](https://github.com/EduardTranslates/novachat-dashboard) | Loc Eng | Medium |
| **P2** | Replace brittle refund-policy regex assertions with calibrated LLM-as-a-judge — ✅ **Implemented (`20/20` calibration agreement)** | AI QA | Medium |
| **P2** | Establish `QUERY` escalation SLA with Product Owners for policy edge cases (e.g., downgrade vs. cancellation rules) | Product / QA | Low |



## Authorship & AI-Assistance Note

Evaluation architecture, MQM audit, defect rationales, two bilingual ES/CA glossary profiles — **Core (6 terms) and Extended (104 terms, including Core)** in the companion dashboard — deterministic Python LQA rules, Promptfoo test cases, adversarial calibration traps, and 100% of human review (72 answers + 20 calibration labels) were designed, written, and verified by the author. AI coding assistance was used to accelerate frontend scaffolding for the companion Next.js web dashboard (`novachat-dashboard`).


## 9b. Methodological Evolution: From NovaChat to CIARA (`ciara-es-ca-lqa` v1.1.1)

This repository is the **empirical research baseline (`v1`)**: its recorded 72-answer evaluation (`evals/RESULTS.md`) and 144-verdict cross-judge bias audit (`evals/EXP01_BIAS_AUDIT.md`) are **frozen as immutable historical evidence** so all published figures remain reproducible without silent drift.

The reusable, client-agnostic evaluation toolkit born out of these findings now lives in its own MIT-licensed repository: **[CIARA — Catalan-Iberian AI Review & Audit (`ciara-es-ca-lqa` v1.1.1)**](https://github.com/EduardTranslates/ciara-es-ca-lqa). Key evolutions built on top of NovaChat:

- **Client-agnostic Layer 1 CLI:** `--project` client overrides, 104-term strict-accent SaaS glossary, Option B homograph-safe Catalan filtering (`pago`/`fallo` with explicit C12 handoff), empty-translation checks, defect consolidation, `--recheck` verification loop, URL-safe punctuation checks, and `es`/`ca`/`en` localized reports.

- **Expanded Layer 2 Rubric (`C1`–`C15`):** Adds Source-to-Target Semantic Fidelity (`C14` + locale-aware numeric, signed/unit, currency, and negation hints) and Residual Orthography (`C15`), multi-turn stateful rules, and `NOT_EVALUATED` / `NOT_APPLICABLE` / `ERROR` status discipline.

- **Strict Calibration vs. Regression Isolation:** Keeps calibration fixtures separate from historical regression and future blind evaluation sets. Any future full re-evaluation of NovaChat's 72 answers using CIARA (`L1 + L2`) will be published separately as **Evaluation v2** without overwriting `v1` or `EXP-01`.

## 10. Portfolio Files

| File / Repo | Description |
| - | - |
| [`README.md`](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/README.md) | This case study and methodology overview |
| [`LICENSE`](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/LICENSE) | MIT License for original code and documentation |
| `assets/overview.png`, `sandbox-compare.png`, `live-checker.png` | Live dashboard screenshots (Section 7) |
| [`defect_log.csv`](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/defect_log.csv) | Full MQM-adapted defect log (28 defects: 13 UI, 8 system, 4 AI, 3 onboarding) |
| [`lqa-checker/`](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/lqa-checker/) | Zero-dependency Python UI checker (`lqa_checks.py`), synthetic strings (`sample_strings.csv`), external glossary (`glossary.csv`), rules & unit tests |
| [`evals/`](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/evals/) | Promptfoo suite (`eval_cases.jsonl`), baseline & grounded prompts, Python assertions, calibrated refund judge, mock & recorded outputs |
| [`evals/RESULTS.md`](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/evals/RESULTS.md) | Case-by-case evaluation report, human review analysis, judge calibration & limitations |
| [`evals/EXP01_BIAS_AUDIT.md`](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/evals/EXP01_BIAS_AUDIT.md) | Cross-judge bias & Catalan rationale audit (`gemini-3.6-flash` vs. `qwen/qwen3.8-27b`, 72 answers, offline reproducible via `judge_bias_audit.py`) |
| [`evals/recorded/human_review.csv`](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/evals/recorded/human_review.csv) | Automatic result and human verdict for all 72 recorded answers across 4 models |
| [`novachat-dashboard`](https://github.com/EduardTranslates/novachat-dashboard) | Companion Next.js + Vercel Python Serverless interactive web app (Core/Extended glossary profiles) & CI integrity tests |



| [CIARA Agent Skill & CLI (`ciara-es-ca-lqa` v1.1.1)](https://github.com/EduardTranslates/ciara-es-ca-lqa) | Standalone, client-agnostic ES/CA LQA Agent Skill & Python CLI evolved from NovaChat (104-term glossary, C1–C15 rubric, `--recheck`, calibration isolation) |

## 11. Next Steps (Future Work)

- **Pre-registered follow-up protocols:** Freeze constructs, hypotheses, metrics, and failure criteria in writing before launching API calls for upcoming experiments (e.g., verbosity/position bias and ES/CA/EN code-switching), and persist raw API response metadata (`modelVersion`, token counts, timestamps) in every cache entry.

- **Independent held-out judge validation:** Freeze the refund-policy judge rubric and evaluate it on a fresh set of unseen ES/CA policy responses written independently of calibration tuning.

- **Expanded cross-vendor judge validation:** Building on the 72-answer cross-judge audit in [`evals/EXP01_BIAS_AUDIT.md`](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/evals/EXP01_BIAS_AUDIT.md) (`gemini-3.6-flash` vs. `qwen/qwen3.8-27b`), add a third judge family (e.g., Claude or GPT-class) and extend cross-vendor checks to the refund calibration and independent held-out sets.

- **Catalan morphology checks:** Explore lightweight morphological/POS checks (e.g., LanguageTool or spaCy Catalan rules) for clitic pronoun clusters and imperative vs. indicative drift.


## 12. License & Author

Unless otherwise noted, the original code and accompanying documentation in this repository are released under the [MIT License](file:///C:/Users/eduar/Documents/NOVACHAT/Main/novachat-es-ca-lqa-main-v4/novachat-es-ca-lqa-main/LICENSE).

Third-party materials and model-generated outputs are not covered by this license grant. Model-generated outputs include the recorded answers in `evals/recorded/responses.json`, the real Gemini answers in `evals/judge_calibration.jsonl`, and the judge verdicts and rationales in `evals/recorded/judge_verdicts.json`, `evals/recorded/judge_calibration_results.csv`, `evals/recorded/exp01_bias_verdicts.json`, and `evals/recorded/exp01_bias_comparison.csv`.

**Author:** Eduard Aliod Gil — AI QA Reviewer & Localization Specialist (`ES / CA / EN`) 🔗 [LinkedIn](https://www.linkedin.com/in/eduardtranslates) · 🚀 [Live NovaChat App](https://novachat-es-ca-lqa.vercel.app/) · 📩 [eduardtranslates@gmail.com](mailto:eduardtranslates@gmail.com)

*Self-initiated portfolio project · September–November 2026.*

