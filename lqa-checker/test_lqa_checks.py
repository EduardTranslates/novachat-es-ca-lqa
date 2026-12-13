"""Regression & adversarial tests for NovaChat Layer 1 LQA checks (CIARA 1.1.1 parity).

Run with `python -m pytest` or standalone `python test_lqa_checks.py`.
"""

import csv
import json
from pathlib import Path

from lqa_checks import (
    check_catalan,
    check_catalan_in_es,
    check_gendered,
    check_inverted_punctuation,
    check_placeholders,
    check_untranslated,
    consolidate,
    load_csv,
    run,
)

HERE = Path(__file__).resolve().parent
RULES = json.loads((HERE / "rules.json").read_text(encoding="utf-8"))
GLOSSARY = load_csv(HERE / "glossary.csv")
CFG = {"rules": RULES, "glossary": GLOSSARY}


def row(target, source="x", locale="es-ES", max_chars="100"):
    return {
        "id": "T",
        "locale": locale,
        "source": source,
        "target": target,
        "max_chars": max_chars,
    }


def test_placeholder_typo_and_positional_order():
    assert check_placeholders(row("Tienes {cuont}", "You have {count}"), CFG)
    assert not check_placeholders(row("Tienes {count}", "You have {count}"), CFG)
    assert check_placeholders(row("%d %s", "%s %d"), CFG)
    assert not check_placeholders(row("%2$d %1$s", "%1$s %2$d"), CFG)


def test_empty_and_whitespace_only_targets_caught():
    for empty in ("", "   ", "\t\n"):
        issues = run([row(empty, source="Try again later")], CFG)
        assert len(issues) == 1 and issues[0]["check"] == "missing_translation"
        assert issues[0]["severity"] == "Major"


def test_punt_volat_and_obsolete_diacritic():
    assert check_catalan(row("intel.ligència", locale="ca-ES"), CFG)
    assert not check_catalan(row("intel·ligència", locale="ca-ES"), CFG)
    issues = check_catalan(row("Vés a Configuració", locale="ca-ES"), CFG)
    assert [i for i in issues if i["check"] == "obsolete_diacritic"]
    assert not check_catalan(row("Ves a Configuració", locale="ca-ES"), CFG)


def test_catalan_in_es_activated():
    issues = check_catalan_in_es(row("Ve a Configuració > Subscripció", locale="es-ES"), CFG)
    assert len(issues) == 1 and issues[0]["check"] == "catalan_in_es"
    assert not check_catalan_in_es(row("Ve a Ajustes > Suscripción", locale="es-ES"), CFG)


def test_inverted_punctuation_multi_sentence_and_urls():
    for bad in (
        "Quieres salir?",
        "¿Listo? Seguimos?",
        "Has visto https://ejemplo.es?",
        "Entra en www.ejemplo.es!",
        "¿Viste https://ejemplo.es? Lo has probado?",
        "Funciona [este enlace](https://ejemplo.es/?q=1)?",
    ):
        assert check_inverted_punctuation(row(bad), CFG), bad

    for good in (
        "¿Quieres salir?",
        "Visita HTTPS://ejemplo.es/?q=1",
        "Abre WWW.ejemplo.es/?a=2",
        "¿Viste https://ejemplo.es? ¿Lo has probado?",
        "¿Funciona [este enlace](https://ejemplo.es/?q=1)?",
    ):
        assert not check_inverted_punctuation(row(good), CFG), good


def test_inclusive_language_salutations_and_neutral_phrases():
    for bad_es in (
        "¡Bienvenido, {name}!",
        "Hola, estimado cliente:",
        "Estimado suscriptor:",
        "Estimados suscriptores:",
        "Estimado lector:",
        "Estimados lectores:",
    ):
        assert check_gendered(row(bad_es, locale="es-ES"), CFG), bad_es
    for bad_ca in ("Estimat subscriptor:", "Estimats subscriptors:", "Estimats clients,"):
        assert check_gendered(row(bad_ca, locale="ca-ES"), CFG), bad_ca

    for safe_es in (
        "¡Hola de nuevo, {name}!",
        "Tiempo estimado de espera: 2 minutos.",
        "El servidor está conectado.",
        "Usa el correo registrado.",
        "Estimado suscriptore",
        "Estimado equipo,",
    ):
        assert not check_gendered(row(safe_es, locale="es-ES"), CFG), safe_es
    for safe_ca in (
        "Hola de nou, {name}!",
        "El temps estimat és de dos minuts.",
        "El compte està registrat.",
    ):
        assert not check_gendered(row(safe_ca, locale="ca-ES"), CFG), safe_ca


def test_untranslated_glossary_case_insensitive():
    assert check_untranslated(row("Upgrade", source="Upgrade"), CFG)
    assert not check_untranslated(row("OK", source="OK"), CFG)


def test_sample_strings_exact_parity_and_consolidation():
    sample_rows = load_csv(HERE / "sample_strings.csv")
    issues = run(sample_rows, CFG)
    defects = consolidate(issues)

    with (HERE / "qa_report.csv").open(encoding="utf-8", newline="") as f:
        expected = list(csv.DictReader(f))

    assert issues == expected, "Output diverged from qa_report.csv"
    assert len(issues) == 14
    assert len(defects) == 12
    ui012 = next(d for d in defects if d["id"] == "UI-012")
    assert set(ui012["signals"]) == {"castilianism", "glossary"}


def test_rules_json_has_zero_dead_keys():
    assert set(RULES.keys()) == {
        "gendered_terms",
        "castilianisms_ca",
        "obsolete_diacritics_ca",
        "catalan_ui_terms_in_es",
        "allow_identical",
    }
    for loc in ("es-ES", "ca-ES"):
        for dead in ("registrado", "conectado", "registrat", "connectat"):
            assert dead not in RULES["gendered_terms"][loc]


def test_historical_core_and_batch_ids():
    for source, target, locale in [("Save", "Guarda", "es-ES"),
                                   ("Subscription", "Suscripciones", "es-ES"),
                                   ("Save", "Desar", "ca-ES")]:
        assert [x["check"] for x in run([row(target, source, locale)], CFG)] == ["glossary"]
    assert not run([row("Hola 👋", max_chars="6")], CFG)
    assert run([row("Hola 👋", max_chars="5")], CFG)[0]["check"] == "length_limit"
    try:
        run([row("Hola"), row("Adiós")], CFG)
    except ValueError as exc:
        assert "unique" in str(exc)
    else:
        raise AssertionError("Duplicate IDs accepted")


if __name__ == "__main__":
    passed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
            passed += 1
    print(f"\nAll {passed} tests passed.")
