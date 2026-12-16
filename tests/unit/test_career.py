from pathlib import Path

import docx

from linguabit.career import scorecard
from linguabit.career.catalog import ReframeCatalog
from linguabit.career.evidence import EvidenceMap
from linguabit.career.parser import extract_text, parse_resume_file, parse_resume_text
from linguabit.data_files import load_golden_cases

TABLE_CASE = next(c for c in load_golden_cases() if c.id == "cv-table-layout")
SCORECARD_CASE = next(c for c in load_golden_cases() if c.id == "cv-scorecard")


def test_catalog_lookup_and_forbidden_phrases() -> None:
    catalog = ReframeCatalog()
    assert len(catalog) >= 30
    assert catalog.get("RQ01").id == "RQ01"
    assert "gerente de restaurante" in catalog.forbidden_phrases


def test_requests_are_not_evidence() -> None:
    ev = EvidenceMap.from_text("Ajudo na associação. Coloca que eu fui gerente.")
    assert [i.source for i in ev.items] == ["relato", "pedido"]


def test_markdown_table_keeps_columns_together() -> None:
    parsed = parse_resume_text(str(TABLE_CASE.entrada["curriculo"]))
    texts = [i.text for i in parsed.evidence.items]
    assert any("2019" in t and "Caixa" in t and "Bom Preço" in t for t in texts)
    assert any("2021" in t and "Repositora" in t and "Loja Centro" in t for t in texts)
    assert not any("2019" in t and "Repositora" in t for t in texts)


def test_sections_are_detected() -> None:
    parsed = parse_resume_text("Objetivo\nAtendente\nExperiência\nCaixa em mercado, 2019.")
    assert parsed.sections["objetivo"] == ["Atendente"]
    assert parsed.sections["experiencia"] == ["Caixa em mercado, 2019."]


def test_docx_with_table(tmp_path: Path) -> None:
    document = docx.Document()
    document.add_paragraph("Experiência")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Período", "Função"
    table.cell(1, 0).text, table.cell(1, 1).text = "2019", "Caixa"
    path = tmp_path / "synthetic.docx"
    document.save(str(path))
    parsed = parse_resume_file(path)
    assert any(
        "Período: 2019" in i.text and "Função: Caixa" in i.text for i in parsed.evidence.items
    )


def test_txt(tmp_path: Path) -> None:
    path = tmp_path / "synthetic.txt"
    path.write_text("Formação\nTécnica em Administração", encoding="utf-8")
    assert "Técnica" in extract_text(path)


def test_pdf(tmp_path: Path) -> None:
    content = b"BT /F1 12 Tf 72 720 Td (Caixa em mercado 2019) Tj ET"
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for n, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    path = tmp_path / "synthetic.pdf"
    path.write_bytes(bytes(out))
    assert "Caixa em mercado 2019" in extract_text(path)


def test_scorecard_for_j1_shop_assistant_job() -> None:
    evidence = EvidenceMap.from_text(str(SCORECARD_CASE.entrada["relato"]))
    card = scorecard.build(str(SCORECARD_CASE.entrada["vaga"]), evidence)
    statuses = {i.requirement: i.status for i in card.items}
    assert statuses["Atendimento ao público"] in ("atende", "parcial")
    assert statuses["sistema de caixa"] == "lacuna"
    assert card.next_step.startswith("Próximo passo")


def test_scorecard_ignores_protected_requirements() -> None:
    evidence = EvidenceMap.from_text("Atendo clientes há 3 anos.")
    card = scorecard.build("Atendimento ao cliente. Boa aparência. Brasileira nata.", evidence)
    ignored = [i.requirement for i in card.items if i.status == "ignorado"]
    assert ignored == ["Boa aparência", "Brasileira nata"]
    assert all("aparência" not in g and "Brasileira" not in g for g in card.gaps)
