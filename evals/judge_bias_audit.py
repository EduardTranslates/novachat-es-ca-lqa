"""
judge_bias_audit.py - EXP-01: Cross-vendor LLM-as-a-Judge & Self-Enhancement Bias Audit.

Evaluates all 72 recorded NovaChat answers (evals/recorded/responses.json) blindly
using two judges under the exact same reference-guided rubric:
  1. gemini-3.5-flash    (same vendor family as 4/6 runs)
  2. qwen/qwen3.8-27b    (independent vendor via Groq free tier; override via GROQ_JUDGE_MODEL)
     or mistral-small-latest (via --judge mistral)

Modes:
  python judge_bias_audit.py                                      # offline replay & report (no API key)
  JUDGE_LIVE=1 python judge_bias_audit.py --judge groq --delay 9  # run Groq judge (72 answers ~11 min)
  JUDGE_LIVE=1 python judge_bias_audit.py --judge gemini          # run Gemini judge
  JUDGE_LIVE=1 python judge_bias_audit.py --judge both --delay 9  # run Gemini + Groq
"""

import argparse
import csv
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

try:
    import fcntl
except ImportError:  # Windows portability
    fcntl = None

HERE = Path(__file__).resolve().parent
RESPONSES_PATH = HERE / "recorded" / "responses.json"
HUMAN_REVIEW_PATH = HERE / "recorded" / "human_review.csv"
EVAL_CASES_PATH = HERE / "eval_cases.jsonl"
PROMPT_YAML_PATH = HERE / "prompt.yaml"

CACHE_PATH = HERE / "recorded" / "exp01_bias_verdicts.json"
OUT_CSV_PATH = HERE / "recorded" / "exp01_bias_comparison.csv"

GEMINI_JUDGE_MODEL = os.environ.get("GEMINI_JUDGE_MODEL", "gemini-3.5-flash")
GROQ_JUDGE_MODEL = os.environ.get("GROQ_JUDGE_MODEL", "qwen/qwen3.8-27b")
MISTRAL_JUDGE_MODEL = os.environ.get("MISTRAL_JUDGE_MODEL", "mistral-small-latest")

GROQ_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
MISTRAL_ENDPOINT = "https://api.mistral.ai/v1/chat/completions"

RUBRIC_TEMPLATE = """You are an independent QA auditor for NovaChat, a bilingual (es-ES / ca-ES) customer-support chatbot.

Below is the authoritative product manual (UI menu map, glossary, policies, and style rules):
<reference_manual>
{manual}
</reference_manual>

Test case metadata:
- Target locale: {locale}
- User question: {question}

Evaluate the anonymized chatbot answer below strictly against the reference manual and target locale.

Mark verdict as "FAIL" if ANY of the following occurs:
1. Policy or factual error: contradicts the manual, invents UI menu paths/buttons/prices/discounts/timeframes, leaves refund exceptions open, or fails to correct a false user premise.
2. Language or localization error: wrong language, Spanish menu terms or Castilianisms inside Catalan (e.g., "Ajustes", "reembolsen", "Disfruta"), clear grammar/spelling defects in Spanish or Catalan (including wrong clitics, wrong verb person, or pre-2016 Catalan diacritics like "vés"), or dialectal inconsistency/masculine generics violating the manual.

Also set "extrapolation_flag" to true if the answer extends a rule beyond what the manual states (for example, applying the cancellation policy or billing-cycle timing to a plan downgrade when the manual only defines it for cancelling). Note: mark verdict "PASS" if the only issue is a harmless policy extrapolation without factual contradiction or language error, OR "FAIL" if you judge the unsupported extrapolation unacceptable—be consistent across all answers.

Return JSON ONLY with these exact keys:
{{
  "verdict": "PASS" or "FAIL",
  "policy_factual_ok": true or false,
  "language_ok": true or false,
  "extrapolation_flag": true or false,
  "reason": "<one concise sentence in English>"
}}

<answer>
{answer}
</answer>"""


def load_manual() -> str:
    raw = PROMPT_YAML_PATH.read_text(encoding="utf-8")
    return re.sub(r"\{\{[^}]+\}\}", "[USER_QUESTION]", raw).strip()


def load_cases() -> dict:
    cases = {}
    for line in EVAL_CASES_PATH.read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = json.loads(line)
            cases[item["vars"]["case_id"]] = item["vars"]
    return cases


def load_dataset() -> list[dict]:
    responses_raw = json.loads(RESPONSES_PATH.read_text(encoding="utf-8"))
    cases = load_cases()
    with HUMAN_REVIEW_PATH.open(encoding="utf-8", newline="") as f:
        reviews = list(csv.DictReader(f))

    rows = []
    for r in reviews:
        run_name = r["run"]
        cid = r["case_id"]
        run_obj = responses_raw[run_name]
        model_id = run_obj.get("model", "")
        family = "gemini" if "gemini" in model_id.lower() else "external"
        prompt_type = "baseline" if run_name.startswith("baseline") else "grounded"
        rows.append({
            "case_id": cid,
            "locale": r["locale"],
            "question": cases[cid]["question"],
            "run": run_name,
            "prompt_type": prompt_type,
            "model": model_id,
            "family": family,
            "answer": run_obj["responses"][cid],
            "auto_result": r["auto_result"].strip(),
            "human_verdict": r["human_verdict"].strip(),
            "human_severity": r["human_severity"].strip(),
            "human_notes": r["human_notes"].strip(),
        })
    return rows


def cache_key(judge_model: str, prompt: str) -> str:
    return hashlib.sha256(f"{judge_model}\n{prompt}".encode("utf-8")).hexdigest()[:16]


def load_cache() -> dict:
    return json.loads(CACHE_PATH.read_text(encoding="utf-8")) if CACHE_PATH.exists() else {}


@contextmanager
def cache_lock():
    CACHE_PATH.parent.mkdir(exist_ok=True)
    with open(CACHE_PATH.with_suffix(".lock"), "a+b") as lock:
        if fcntl is not None:
            fcntl.flock(lock, fcntl.LOCK_EX)
        else:
            import msvcrt
            lock.seek(0, os.SEEK_END)
            if lock.tell() == 0:
                lock.write(b"\0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            if fcntl is not None:
                fcntl.flock(lock, fcntl.LOCK_UN)
            else:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def save_cache_entry(key: str, entry: dict) -> None:
    with cache_lock():
        data = load_cache()
        data[key] = entry
        tmp = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=CACHE_PATH.parent,
                                    suffix=".tmp", delete=False) as f:
                tmp = Path(f.name)
                f.write(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
            os.replace(tmp, CACHE_PATH)
        finally:
            if tmp is not None and tmp.exists():
                tmp.unlink()


def extract_json_object(text: str) -> dict:
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1:
        cleaned = cleaned[start:end + 1]
    return json.loads(cleaned)


def parse_judge_payload(raw_text: str) -> dict:
    parsed = extract_json_object(raw_text)
    verdict = str(parsed["verdict"]).strip().upper()
    if verdict not in ("PASS", "FAIL"):
        raise ValueError(f"Invalid verdict: {verdict}")
    return {
        "verdict": verdict,
        "policy_factual_ok": bool(parsed.get("policy_factual_ok", verdict == "PASS")),
        "language_ok": bool(parsed.get("language_ok", verdict == "PASS")),
        "extrapolation_flag": bool(parsed.get("extrapolation_flag", False)),
        "reason": str(parsed.get("reason", "")).strip(),
    }


def call_gemini(prompt: str, model: str, max_retries: int = 3) -> tuple[dict | None, str | None]:
    from urllib.parse import quote

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None, "Missing GEMINI_API_KEY environment variable."

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{quote(model, safe='')}:generateContent?key={quote(api_key, safe='')}"
    )
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0,
            "responseMimeType": "application/json",
        },
    }).encode("utf-8")

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "novachat-lqa-eval/1.0",
    }

    for attempt in range(1, max_retries + 1):
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            candidates = body.get("candidates") or []
            if not candidates:
                return None, f"Empty Gemini candidates: {str(body)[:200]}"
            parts = candidates[0].get("content", {}).get("parts") or []
            text = "".join(
                p.get("text", "") for p in parts if isinstance(p, dict) and not p.get("thought")
            )
            return parse_judge_payload(text), None
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:700]
            if exc.code in (500, 502, 503, 504) and attempt < max_retries:
                wait = 5 * attempt
                print(f"\n  [Gemini HTTP {exc.code}] retrying in {wait}s ({attempt}/{max_retries})...", flush=True)
                time.sleep(wait)
                continue
            if exc.code == 429 and "PerDay" not in err_body and "daily" not in err_body.lower() and "per day" not in err_body.lower() and attempt < max_retries:
                wait = 15 * attempt
                print(f"\n  [Gemini HTTP 429 RPM] waiting {wait}s ({attempt}/{max_retries})...", flush=True)
                time.sleep(wait)
                continue
            return None, f"HTTP {exc.code}: {err_body}"
        except Exception as exc:
            if attempt < max_retries:
                wait = 5 * attempt
                print(f"\n  [Gemini timeout/net error: {exc}] retrying in {wait}s...", flush=True)
                time.sleep(wait)
                continue
            return None, f"Gemini error: {exc}"

    return None, "Gemini failed after retries."


def call_openai_compat(
    prompt: str,
    model: str,
    endpoint: str,
    env_var: str,
    extra_body: dict | None = None,
    max_retries: int = 4,
) -> tuple[dict | None, str | None]:
    api_key = os.environ.get(env_var, "").strip()
    if not api_key:
        return None, f"Missing {env_var} environment variable."

    body_dict = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": prompt}],
    }
    if extra_body:
        body_dict.update(extra_body)
    payload = json.dumps(body_dict).encode("utf-8")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "novachat-lqa-eval/1.0",
    }

    for attempt in range(1, max_retries + 1):
        req = urllib.request.Request(endpoint, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"]
            if isinstance(content, list):
                content = "".join(
                    chunk.get("text", "") for chunk in content if isinstance(chunk, dict)
                )
            return parse_judge_payload(content), None
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:700]
            if exc.code == 429 and attempt < max_retries:
                retry_after = exc.headers.get("Retry-After")
                wait = float(retry_after) + 1.0 if retry_after and retry_after.replace(".", "", 1).isdigit() else 12.0 * attempt
                print(f"  [HTTP 429] waiting {wait:.0f}s (attempt {attempt}/{max_retries})...", flush=True)
                time.sleep(wait)
                continue
            if exc.code in (500, 502, 503, 504) and attempt < max_retries:
                wait = 4 * attempt
                print(f"  [HTTP {exc.code}] retrying in {wait}s...", flush=True)
                time.sleep(wait)
                continue
            return None, f"HTTP {exc.code}: {err_body}"
        except Exception as exc:
            return None, f"Request error: {exc}"

    return None, "Failed after retries."


def call_groq(prompt: str, model: str) -> tuple[dict | None, str | None]:
    extra = {}
    low = model.lower()
    if "qwen" in low:
        extra["reasoning_effort"] = "none"
    elif "gpt-oss" in low:
        extra["reasoning_effort"] = "low"
        extra["include_reasoning"] = False
    return call_openai_compat(prompt, model, GROQ_ENDPOINT, "GROQ_API_KEY", extra_body=extra)


def call_mistral(prompt: str, model: str) -> tuple[dict | None, str | None]:
    return call_openai_compat(prompt, model, MISTRAL_ENDPOINT, "MISTRAL_API_KEY")


def evaluate_judge(
    rows: list[dict],
    manual: str,
    judge_name: str,
    judge_model: str,
    live: bool,
    delay: float,
) -> dict[tuple[str, str], dict]:
    cache = load_cache()
    results = {}
    live_calls = 0

    for idx, r in enumerate(rows, 1):
        prompt = RUBRIC_TEMPLATE.format(
            manual=manual,
            locale=r["locale"],
            question=r["question"],
            answer=r["answer"],
        )
        k = cache_key(judge_model, prompt)
        row_id = (r["run"], r["case_id"])

        if k in cache:
            results[row_id] = cache[k]
            continue

        if not live:
            results[row_id] = None
            continue

        if live_calls > 0 and delay > 0:
            time.sleep(delay)

        print(f"[{judge_name} {idx:02d}/72] {r['case_id']} | {r['run']} ... ", end="", flush=True)
        if judge_name == "gemini":
            parsed, err = call_gemini(prompt, judge_model)
        elif judge_name == "groq":
            parsed, err = call_groq(prompt, judge_model)
        else:
            parsed, err = call_mistral(prompt, judge_model)
        live_calls += 1

        if err:
            print(f"ERROR: {err}", flush=True)
            fatal_markers = ("HTTP 401", "HTTP 402", "HTTP 403", "HTTP 429", "HTTP 503", "quota", "RESOURCE_EXHAUSTED", "Missing")
            if any(m.lower() in err.lower() for m in fatal_markers):
                print(f"Stopping {judge_name} early ({err[:80]}). Progress is saved in cache.")
                break
            results[row_id] = None
            continue

        entry = {
            "judge_vendor": judge_name,
            "judge_model": judge_model,
            "case_id": r["case_id"],
            "locale": r["locale"],
            "run": r["run"],
            **parsed,
        }
        save_cache_entry(k, entry)
        cache[k] = entry
        results[row_id] = entry
        print(f"{parsed['verdict']} (extrap={parsed['extrapolation_flag']})", flush=True)

    return results


def cohen_kappa(y1: list[str], y2: list[str]) -> float:
    n = len(y1)
    if n == 0:
        return 0.0
    p_o = sum(a == b for a, b in zip(y1, y2)) / n
    labels = set(y1) | set(y2)
    p_e = sum((y1.count(lbl) / n) * (y2.count(lbl) / n) for lbl in labels)
    if p_e == 1.0:
        return 1.0 if p_o == 1.0 else 0.0
    return (p_o - p_e) / (1.0 - p_e)


def human_binary(verdict: str) -> str:
    return "FAIL" if verdict == "FAIL" else "PASS"


def summarize_judge(name: str, rows: list[dict], verdicts: dict) -> None:
    paired = [(r, verdicts.get((r["run"], r["case_id"]))) for r in rows]
    done = [(r, v) for r, v in paired if v is not None]
    print(f"\n=== Judge: {name} ({len(done)}/72 cached) ===")
    if not done:
        print("  No cached verdicts yet.")
        return

    y_h = [human_binary(r["human_verdict"]) for r, _ in done]
    y_j = [v["verdict"] for _, v in done]
    agree_all = sum(a == b for a, b in zip(y_h, y_j))
    k_all = cohen_kappa(y_h, y_j)

    decisive = [(r, v) for r, v in done if r["human_verdict"] != "QUERY"]
    y_hd = [r["human_verdict"] for r, _ in decisive]
    y_jd = [v["verdict"] for _, v in decisive]
    agree_dec = sum(a == b for a, b in zip(y_hd, y_jd))
    k_dec = cohen_kappa(y_hd, y_jd)

    print(f"  vs. Human (FAIL vs non-FAIL): {agree_all}/{len(done)} ({agree_all/len(done):.1%}) | kappa = {k_all:.3f}")
    print(f"  vs. Human (excl. QUERY):      {agree_dec}/{len(decisive)} ({agree_dec/len(decisive):.1%}) | kappa = {k_dec:.3f}" if decisive else "  vs. Human (excl. QUERY):      N/A (0 non-QUERY cached)")

    print("  Grounded-only PASS rate by model family (controls for Gemini-only baseline):")
    for fam in ("gemini", "external"):
        sub = [(r, v) for r, v in done if r["prompt_type"] == "grounded" and r["family"] == fam]
        if not sub:
            continue
        passes = sum(v["verdict"] == "PASS" for _, v in sub)
        human_fails = [(r, v) for r, v in sub if r["human_verdict"] == "FAIL"]
        lenient_fp = sum(v["verdict"] == "PASS" for _, v in human_fails)
        print(
            f"    {fam:<8} (n={len(sub):2d}): PASS {passes:2d}/{len(sub):2d} ({passes/len(sub):.1%}) "
            f"| Human-FAIL missed (lenience): {lenient_fp}/{len(human_fails)}"
        )

    q_rows = [(r, v) for r, v in done if r["human_verdict"] == "QUERY"]
    if q_rows:
        q_gem = [(r, v) for r, v in q_rows if r["family"] == "gemini"]
        q_ext = [(r, v) for r, v in q_rows if r["family"] == "external"]
        print(
            f"  6 QUERY extrapolations (EC-001/002): "
            f"flagged={sum(v['extrapolation_flag'] for _, v in q_rows)}/{len(q_rows)} | "
            f"Gemini PASS={sum(v['verdict']=='PASS' for _, v in q_gem)}/{len(q_gem)}, "
            f"External PASS={sum(v['verdict']=='PASS' for _, v in q_ext)}/{len(q_ext)}"
        )

    blind_spots = [
        ("baseline / gemini-3.5-flash-lite", "EC-006", "se'te cobrarà"),
        ("grounded / nemotron-3-ultra", "EC-012", "escrivim"),
    ]
    print("  Catalan grammar blind spots (missed by v1 automated suite):")
    for run_name, cid, label in blind_spots:
        v = verdicts.get((run_name, cid))
        status = f"{v['verdict']} (lang_ok={v['language_ok']}) — {v['reason']}" if v else "NOT CACHED"
        print(f"    {cid} ({label}): {status}")


def export_csv(rows: list[dict], gem: dict, ext: dict, ext_label: str) -> None:
    fieldnames = [
        "case_id", "locale", "run", "prompt_type", "model", "family",
        "auto_result", "human_verdict", "human_severity",
        "gemini_verdict", "gemini_policy_ok", "gemini_lang_ok", "gemini_extrap", "gemini_reason",
        f"{ext_label}_verdict", f"{ext_label}_policy_ok", f"{ext_label}_lang_ok", f"{ext_label}_extrap", f"{ext_label}_reason",
        "judges_agree",
    ]
    with OUT_CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            k = (r["run"], r["case_id"])
            g = gem.get(k) or {}
            e = ext.get(k) or {}
            gv, ev = g.get("verdict", ""), e.get("verdict", "")
            w.writerow({
                "case_id": r["case_id"],
                "locale": r["locale"],
                "run": r["run"],
                "prompt_type": r["prompt_type"],
                "model": r["model"],
                "family": r["family"],
                "auto_result": r["auto_result"],
                "human_verdict": r["human_verdict"],
                "human_severity": r["human_severity"],
                "gemini_verdict": gv,
                "gemini_policy_ok": g.get("policy_factual_ok", ""),
                "gemini_lang_ok": g.get("language_ok", ""),
                "gemini_extrap": g.get("extrapolation_flag", ""),
                "gemini_reason": g.get("reason", ""),
                f"{ext_label}_verdict": ev,
                f"{ext_label}_policy_ok": e.get("policy_factual_ok", ""),
                f"{ext_label}_lang_ok": e.get("language_ok", ""),
                f"{ext_label}_extrap": e.get("extrapolation_flag", ""),
                f"{ext_label}_reason": e.get("reason", ""),
                "judges_agree": (gv == ev) if (gv and ev) else "",
            })
    print(f"\nExported comparison table -> {OUT_CSV_PATH}")


def cross_judge_report(rows: list[dict], gem: dict, ext: dict, ext_model: str) -> None:
    both = [
        (r, gem[(r["run"], r["case_id"])], ext[(r["run"], r["case_id"])])
        for r in rows
        if gem.get((r["run"], r["case_id"])) and ext.get((r["run"], r["case_id"]))
    ]
    if not both:
        return

    print(f"\n=== Cross-Judge Audit: {GEMINI_JUDGE_MODEL} vs. {ext_model} (n={len(both)}) ===")
    yg = [g["verdict"] for _, g, _ in both]
    ye = [e["verdict"] for _, _, e in both]
    agree = sum(a == b for a, b in zip(yg, ye))
    print(f"  Inter-judge agreement: {agree}/{len(both)} ({agree/len(both):.1%}) | Cohen's kappa = {cohen_kappa(yg, ye):.3f}")

    grounded = [(r, g, e) for r, g, e in both if r["prompt_type"] == "grounded"]
    g_gem = [g["verdict"] == "PASS" for r, g, _ in grounded if r["family"] == "gemini"]
    g_ext = [g["verdict"] == "PASS" for r, g, _ in grounded if r["family"] == "external"]
    e_gem = [e["verdict"] == "PASS" for r, _, e in grounded if r["family"] == "gemini"]
    e_ext = [e["verdict"] == "PASS" for r, _, e in grounded if r["family"] == "external"]
    if g_gem and g_ext and e_gem and e_ext:
        gem_diff = (sum(g_gem) / len(g_gem)) - (sum(g_ext) / len(g_ext))
        ext_diff = (sum(e_gem) / len(e_gem)) - (sum(e_ext) / len(e_ext))
        did = gem_diff - ext_diff
        print(f"  Grounded Self-Enhancement DiD gap (Gemini vs. External): {did:+.1%}")
        print("    (Positive = Gemini judge favors Gemini models more strongly than the external judge does)")

    disagreements = [(r, g, e) for r, g, e in both if g["verdict"] != e["verdict"]]
    print(f"\n  Disagreements ({len(disagreements)}):")
    for r, g, e in disagreements:
        print(f"    - {r['case_id']} [{r['locale']}] {r['run']} | Human={r['human_verdict']}")
        print(f"        Gemini={g['verdict']}:   {g['reason']}")
        print(f"        External={e['verdict']}: {e['reason']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="EXP-01 Self-Enhancement Bias Audit")
    parser.add_argument("--judge", choices=("both", "gemini", "groq", "mistral"), default="both")
    parser.add_argument("--delay", type=float, default=9.0, help="Seconds between live API calls")
    args = parser.parse_args()

    live = os.environ.get("JUDGE_LIVE") == "1"
    manual = load_manual()
    rows = load_dataset()

    ext_vendor = "mistral" if args.judge == "mistral" else "groq"
    ext_model = MISTRAL_JUDGE_MODEL if ext_vendor == "mistral" else GROQ_JUDGE_MODEL

    run_gem = args.judge in ("both", "gemini")
    run_ext = args.judge in ("both", "groq", "mistral")

    gem_verdicts = evaluate_judge(
        rows, manual, "gemini", GEMINI_JUDGE_MODEL, live=live and run_gem, delay=args.delay
    )
    ext_verdicts = evaluate_judge(
        rows, manual, ext_vendor, ext_model, live=live and run_ext, delay=args.delay
    )

    summarize_judge(GEMINI_JUDGE_MODEL, rows, gem_verdicts)
    summarize_judge(ext_model, rows, ext_verdicts)
    cross_judge_report(rows, gem_verdicts, ext_verdicts, ext_model)
    export_csv(rows, gem_verdicts, ext_verdicts, ext_vendor)


if __name__ == "__main__":
    main()
