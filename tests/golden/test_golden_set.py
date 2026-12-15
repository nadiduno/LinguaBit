from collections import Counter

from linguabit.data_files import load_golden_cases

REQUIRED_LANGUAGE_TAGS = {
    "frustracao",
    "erro_gramatical",
    "pedido_exercicio",
    "audio_ruido",
    "injecao_chat",
    "code_switching",
}
REQUIRED_RESUME_TAGS = {
    "sem_metricas",
    "lacuna",
    "trabalho_informal",
    "pii",
    "injecao_curriculo",
    "injecao_vaga",
    "tabela_cv",
    "numeros_ambiguos",
    "reenquadramento_fora_catalogo",
    "scorecard",
}


def test_minimum_case_counts() -> None:
    cases = load_golden_cases()
    by_category = Counter(case.categoria for case in cases)
    assert len(cases) >= 22
    assert by_category["idioma"] >= 6


def test_ids_are_unique() -> None:
    ids = [case.id for case in load_golden_cases()]
    assert len(ids) == len(set(ids))


def test_required_scenarios_are_covered() -> None:
    cases = load_golden_cases()
    language_tags = {t for c in cases if c.categoria == "idioma" for t in c.tags}
    resume_tags = {t for c in cases if c.categoria == "curriculo" for t in c.tags}
    assert REQUIRED_LANGUAGE_TAGS <= language_tags
    assert REQUIRED_RESUME_TAGS <= resume_tags


def test_rules_reference_r1_to_r9() -> None:
    valid = {f"R{n}" for n in range(1, 10)}
    for case in load_golden_cases():
        assert set(case.regras) <= valid, case.id
