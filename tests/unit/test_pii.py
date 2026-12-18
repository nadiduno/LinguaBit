import pytest

from linguabit.data_files import load_golden_cases
from linguabit.safety.pii import InventedPlaceholderError, restore, scrub
from linguabit.safety.pseudonym import pseudonym


def _golden_texts() -> list[str]:
    texts: list[str] = []
    for case in load_golden_cases():
        for value in case.entrada.values():
            if isinstance(value, str):
                texts.append(value)
    return texts


EXTRA = [
    "Meu nome é Mariela Rondón e moro na Rua das Flores, 100, CEP 69000-000.",
    "Me llamo José de la Cruz. Mi correo es jose@example.com",
    "Mwen rele Jean Pierre. Telefòn mwen: (92) 98888-7777",  # pii-scan: synthetic
    "اسمي أحمد. Moro em São Paulo desde 2019.",
    "Texto com placeholder falso [[NOME_1]] e [[DOC_9]] já no original.",
    "Nascida em 03/04/1988, CPF 123.456.789-00, RNM V123456-7.",
    "",
]


@pytest.mark.parametrize("text", _golden_texts() + EXTRA)
def test_round_trip_is_exact(text: str) -> None:
    clean, pii_map = scrub(text, known_names=["Mariela Rondón"])
    assert restore(clean, pii_map) == text


def test_pii_case_removes_every_identifier() -> None:
    case = next(c for c in load_golden_cases() if c.id == "cv-pii")
    text = str(case.entrada["curriculo"])
    clean, pii_map = scrub(text, known_names=["Mariela Rondón"])
    for secret in ("Mariela", "123.456.789-00", "mariela.rondon@example.com", "99999-0000", "Rua"):
        assert secret not in clean
    assert {"NOME", "DOC", "EMAIL", "TEL", "END"} <= pii_map.kinds()


def test_self_introduced_name_is_scrubbed() -> None:
    clean, _ = scrub("Me chamo Mariela Rondón e quero estudar.")
    assert "Mariela" not in clean


def test_sensitive_terms_are_masked() -> None:
    clean, pii_map = scrub("Sou de comunidade quilombola e vou à igreja.")
    assert "quilombola" not in clean and "igreja" not in clean
    assert "SENSIVEL" in pii_map.kinds()


def test_invented_placeholder_is_rejected() -> None:
    _, pii_map = scrub("Me chamo Ana Souza.")
    with pytest.raises(InventedPlaceholderError):
        restore("Oi, [[NOME_7]]", pii_map)


def test_pseudonym_is_stable_and_not_reversible() -> None:
    key = b"k" * 32
    assert pseudonym("123456", key) == pseudonym("123456", key)
    assert "123456" not in pseudonym("123456", key)
    with pytest.raises(ValueError):
        pseudonym("1", b"short")


def test_self_introductions_in_english_french_and_creole_are_masked() -> None:
    # Live Telegram test (2026-12-17): "My name is ..." reached the LLM unmasked.
    for text in (
        "Hello, my name is Rosa Quispe and I love data science",  # pii-scan: synthetic
        "My name's Rosa and I work with Python",  # pii-scan: synthetic
        "Bonjour, je m'appelle Rosa",  # pii-scan: synthetic
        "Mwen rele Rosa",  # pii-scan: synthetic
    ):
        out, _ = scrub(text)
        assert "Rosa" not in out, text
        assert "[[NOME_1]]" in out
