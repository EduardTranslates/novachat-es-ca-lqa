"""
lqa_checks.py - Automated LQA regression checks for ES/CA UI strings.

Implements the deterministic Layer 1 checks from the NovaChat LQA case study
(synthetic data only), harmonized with CIARA v1.1.1 (ciara-es-ca-lqa):
  - Empty / whitespace-only targets (missing_translation)
  - Positional printf (%s/%d) and named ICU ({name}) placeholder parity
  - Contextual inclusive greetings (suscriptor/suscriptores, lector/lectores;
    no false positives on 'Tiempo estimado' or non-human participles)
  - Bidirectional ES/CA UI leakage (castilianism in ca-ES + catalan_in_es in es-ES)
  - Case-insensitive URL handling that preserves trailing prose punctuation (?/!)
  - Defect consolidation (raw signals vs. deduplicated whole-string defects)

Standard library only: no installs needed.

Usage:
    python lqa_checks.py                       # uses the default sample files
    python lqa_checks.py --strings my.csv --out my_report.csv
"""

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Placeholders: ICU-style {name} and printf-style %s / %d / %1$s
PLACEHOLDER_RE = re.compile(r"\{[a-zA-Z_][a-zA-Z0-9_]*\}|%(?:\d+\$)?[sd]")

ESTIMADO_ADDRESSEE_RE = (
    r"(?:clientes?|clients?|usuari(?:o|os|s)?|suscriptor(?:es)?|subscriptors?|"
    r"lector(?:es)?|lectors?|miembros?|membres?|\{name\})(?!\w)"
)

# Hide internal URL punctuation but keep surrounding prose, including
# questions ending in a link, quoted links and Markdown link boundaries.
_URL = re.compile(r"""\b(?:https?://|www\.)[^\s<>"«»“”¿¡]+""", re.I)


def _url_boundary(match):
    url = match.group()
    tail = url[len(url.rstrip("?!.,:;…)]}'’")):]
    return " " + tail


def find_placeholders(text):
    tokens = PLACEHOLDER_RE.findall(text)
    positional = [t for t in tokens if t in ("%s", "%d")]
    return positional + sorted(t for t in tokens if t not in ("%s", "%d"))


def issue(row, check, category, severity, message):
    return {
        "id": row["id"],
        "locale": row["locale"],
        "check": check,
        "mqm_category": category,
        "severity": severity,
        "message": message,
        "target": row["target"],
    }


def _has_source(row):
    return bool(str(row.get("source") or "").strip())


# --- Individual checks -------------------------------------------------------

def check_placeholders(row, cfg):
    """Regression test 1: ICU/printf variables must match source exactly."""
    if not _has_source(row):
        return []
    src, tgt = find_placeholders(row["source"]), find_placeholders(row["target"])
    if src != tgt:
        return [issue(row, "placeholder_mismatch", "Accuracy", "Major",
                      f"Source has {src}, target has {tgt}")]
    return []


def check_length(row, cfg):
    """Regression test 4: target must fit the UI character limit."""
    raw_limit = row.get("max_chars")
    if raw_limit is None or str(raw_limit).strip() == "":
        return []
    limit = int(raw_limit)
    if limit <= 0:
        return []
    length = len(row["target"])
    if length > limit:
        return [issue(row, "length_limit", "UX clarity", "Major",
                      f"{length} chars, limit is {limit} (+{length - limit})")]
    return []


def check_gendered(row, cfg):
    """Regression test 5: no masculine-generic greetings (inclusive language policy)."""
    terms = cfg["rules"].get("gendered_terms", {}).get(row["locale"], [])
    tgt = str(row["target"])
    found = []
    for t in terms:
        word = re.escape(t)
        if t.lower().startswith("estim"):
            pattern = rf"(?:^|[\s¡¿,;:\(\[\"'«]){word}\s+{ESTIMADO_ADDRESSEE_RE}"
        else:
            pattern = rf"\b{word}\b"
        if re.search(pattern, tgt, re.IGNORECASE):
            found.append(t)
    if found:
        return [issue(row, "gendered_language", "Cultural / dialectal appropriateness", "Major",
                      f"Masculine generic found: {', '.join(found)}")]
    return []


def check_untranslated(row, cfg):
    """Target identical to source (unless on allow list or approved in glossary)."""
    if not _has_source(row):
        return []
    src = row["source"].strip()
    tgt = row["target"].strip()
    src_cf = src.casefold()
    approved_identical = any(
        str(e.get("en", "")).casefold() == src_cf == str(e.get(row["locale"], "")).casefold()
        for e in cfg.get("glossary", [])
    )
    if (src == tgt
            and src not in cfg["rules"].get("allow_identical", [])
            and not approved_identical):
        return [issue(row, "untranslated", "Accuracy", "Major",
                      "Target is identical to source")]
    return []


def check_glossary(row, cfg):
    """If the source contains a glossary term, the approved target must appear."""
    if not _has_source(row):
        return []
    issues = []
    occupied = []
    locale = row["locale"]
    match_key = "es_match" if locale == "es-ES" else "ca_match"
    for entry in sorted(cfg.get("glossary", []), key=lambda e: -len(e["en"])):
        approved = entry.get(locale, "")
        en_term = entry.get("en", "")
        if not approved or not en_term:
            continue
        spans = [
            m.span()
            for m in re.finditer(rf"\b{re.escape(en_term)}\b", row["source"], re.IGNORECASE)
            if not any(a < m.end() and m.start() < b for a, b in occupied)
        ]
        occupied.extend(spans)
        if not spans:
            continue
        pattern = entry.get(match_key)
        if pattern:
            matched = bool(re.search(rf"\b(?:{pattern})\b", row["target"], re.IGNORECASE))
        else:
            # Word boundary: "Configuració" must not match inside "Configuración"
            matched = bool(re.search(rf"\b{re.escape(approved)}\b", row["target"], re.IGNORECASE))
        if not matched:
            issues.append(issue(row, "glossary", "Terminology", "Minor",
                                f"'{en_term}' should be '{approved}'"))
    return issues


def check_inverted_punctuation(row, cfg):
    """ES only: questions and exclamations need opening ¿ / ¡ (ignoring internal URL marks)."""
    if row["locale"] != "es-ES":
        return []
    clean = _URL.sub(_url_boundary, str(row["target"]))
    issues = []
    if len(re.findall(r"[?]+", clean)) > clean.count("¿"):
        issues.append(issue(row, "missing_inverted_mark", "Fluency", "Minor",
                            "Question without opening '¿'"))
    if len(re.findall(r"!+", clean)) > clean.count("¡"):
        issues.append(issue(row, "missing_inverted_mark", "Fluency", "Minor",
                            "Exclamation without opening '¡'"))
    return issues


def check_catalan(row, cfg):
    """CA only: punt volat (l·l), obsolete diacritics and Castilianisms."""
    if row["locale"] != "ca-ES":
        return []
    tgt = row["target"]
    issues = []
    if re.search(r"l[.•\-]l", tgt, re.IGNORECASE):
        issues.append(issue(row, "punt_volat", "Fluency", "Minor",
                            "Wrong middle dot: use 'l·l'"))
    obsolete = [w for w in cfg["rules"].get("obsolete_diacritics_ca", [])
                if re.search(rf"\b{re.escape(w)}\b", tgt, re.IGNORECASE)]
    if obsolete:
        issues.append(issue(row, "obsolete_diacritic", "Fluency", "Minor",
                            f"Pre-2016 diacritic (IEC reform): {', '.join(obsolete)}"))
    found = [w for w in cfg["rules"].get("castilianisms_ca", [])
             if re.search(rf"\b{re.escape(w)}\b", tgt, re.IGNORECASE)]
    if found:
        issues.append(issue(row, "castilianism", "Cultural / dialectal appropriateness", "Major",
                            f"Castilianized form: {', '.join(found)}"))
    return issues


def check_catalan_in_es(row, cfg):
    """ES only: detect Catalan UI terms leaking into Peninsular Spanish."""
    if row["locale"] != "es-ES":
        return []
    tgt = str(row["target"])
    terms = cfg["rules"].get("catalan_ui_terms_in_es", [])
    found = [w for w in terms if re.search(rf"\b{re.escape(w)}\b", tgt, re.IGNORECASE)]
    if found:
        return [issue(row, "catalan_in_es", "Cultural / dialectal appropriateness", "Major",
                      f"Catalan term in es-ES text: {', '.join(found)}")]
    return []


def check_whitespace(row, cfg):
    """Double spaces and leading/trailing whitespace."""
    tgt = row["target"]
    issues = []
    if "  " in tgt:
        issues.append(issue(row, "double_space", "Fluency", "Minor",
                            "Double space in target"))
    if tgt != tgt.strip():
        issues.append(issue(row, "edge_whitespace", "Fluency", "Minor",
                            "Leading or trailing whitespace"))
    return issues


CHECKS = [
    check_placeholders, check_length, check_gendered, check_untranslated,
    check_glossary, check_inverted_punctuation, check_catalan,
    check_catalan_in_es, check_whitespace,
]


# --- Runner & Consolidation --------------------------------------------------

def load_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def run(rows, cfg):
    issues = []
    seen = set()
    for row in rows:
        row_id = row.get("id")
        if row_id is None or not str(row_id).strip() or row_id in seen:
            raise ValueError(f"Each row needs a unique non-blank ID. Invalid ID: {row_id!r}")
        seen.add(row_id)
        if not str(row.get("target", "")).strip():
            issues.append(issue(row, "missing_translation", "Accuracy", "Major",
                                "Empty target"))
            continue
        for check in CHECKS:
            issues.extend(check(row, cfg))
    return issues


def consolidate(issues):
    """Combine corroborating glossary signals for the same whole-string error."""
    groups = []
    priority = {"Minor": 1, "Major": 2, "Critical": 3}
    for item in sorted(issues, key=lambda x: -priority[x["severity"]]):
        if item["check"] == "glossary":
            match = next(
                (
                    g for g in groups
                    if g["id"] == item["id"]
                    and (
                        g["check"] == "untranslated"
                        or (
                            g["check"] in {"castilianism", "catalan_in_es"}
                            and g["target"].strip().casefold()
                            == g["message"].split(": ")[-1].casefold()
                        )
                    )
                ),
                None,
            )
            if match:
                match["signals"].append(item["check"])
                continue
        groups.append(dict(item, signals=[item["check"]]))
    return groups


def main():
    parser = argparse.ArgumentParser(description="ES/CA LQA regression checks")
    parser.add_argument("--strings", default=str(HERE / "sample_strings.csv"))
    parser.add_argument("--glossary", default=str(HERE / "glossary.csv"))
    parser.add_argument("--rules", default=str(HERE / "rules.json"))
    parser.add_argument("--out", default=str(HERE / "qa_report.csv"))
    args = parser.parse_args()

    with open(args.rules, encoding="utf-8") as f:
        rules = json.load(f)
    cfg = {"rules": rules, "glossary": load_csv(args.glossary)}
    rows = load_csv(args.strings)

    issues = run(rows, cfg)
    defects = consolidate(issues)

    with open(args.out, "w", encoding="utf-8", newline="") as f:
        fields = ["id", "locale", "check", "mqm_category", "severity", "message", "target"]
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(issues)

    flagged = {i["id"] for i in issues}
    print(f"Strings checked: {len(rows)} | Signals: {len(issues)} | "
          f"Consolidated defects: {len(defects)} | Strings with issues: {len(flagged)}")
    for sev in ("Critical", "Major", "Minor"):
        print(f"  {sev:<8} {Counter(i['severity'] for i in issues)[sev]} signals "
              f"({Counter(d['severity'] for d in defects)[sev]} defects)")
    print("By check:")
    for check, n in Counter(i["check"] for i in issues).most_common():
        print(f"  {check:<22} {n}")
    print(f"Report written to {args.out}")


if __name__ == "__main__":
    main()
