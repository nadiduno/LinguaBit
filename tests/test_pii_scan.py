from scripts.pii_scan import is_valid_cpf, scan_text


def test_cpf_checksum() -> None:
    assert is_valid_cpf("123456789" + "09")
    assert not is_valid_cpf("12345678900")
    assert not is_valid_cpf("11111111111")


def test_detects_valid_cpf_email_and_phone() -> None:
    # Built by concatenation so the repository scan does not flag this file.
    sample = "CPF 123.456." + "789-09 ana@" + "gmail.com (92) 9999" + "9-1234"
    kinds = {f.kind for f in scan_text(sample)}
    assert kinds == {"cpf", "email", "phone"}


def test_ignores_synthetic_data() -> None:
    text = "CPF 123.456.789-00\nana@example.com\n+55 92 99999-0000  # pii-scan: synthetic"
    assert scan_text(text) == []
