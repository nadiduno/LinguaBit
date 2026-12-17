"""Run the resume cases of the golden set through the real pipeline (manual, never in CI).

Only synthetic cases (R4), so the Gemini free tier is allowed (ADR-0007). Shows the cost estimate
and asks before spending (R7). Writes a Markdown report for human review and, with --record,
the HTTP exchanges as cassettes in tests/cassettes/live/.

Usage:
  uv run python scripts/eval_cv_live.py --provider gemini [--record] [--yes] [--case cv-gap]
  uv run python scripts/eval_cv_live.py --provider anthropic
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO_ROOT / "src"), str(REPO_ROOT / "scripts")]

import anthropic  # noqa: E402
import httpx2  # noqa: E402
import yaml  # noqa: E402

from eval_language_live import (  # type: ignore[import-not-found]  # noqa: E402
    LIVE_CASSETTES,
    RecordingTransport,
)
from linguabit.agents.base import AgentContext, AgentFailure  # noqa: E402
from linguabit.career.catalog import ReframeCatalog  # noqa: E402
from linguabit.career.pipeline import (  # noqa: E402
    CvResult,
    CvSource,
    estimate_cv,
    run_cv_pipeline,
    split_header,
)
from linguabit.cli import load_env  # noqa: E402
from linguabit.data_files import (  # noqa: E402
    GoldenCase,
    load_golden_cases,
    without_scan_markers,
)
from linguabit.llm.anthropic_client import AnthropicClient  # noqa: E402
from linguabit.llm.client import LLMClient  # noqa: E402
from linguabit.llm.factory import GEMINI_FREE_WARNING  # noqa: E402
from linguabit.llm.gemini_client import GEMINI_BASE_URL, GeminiClient  # noqa: E402
from linguabit.llm.resilient import MemoryReviewQueue, PrintNotifier, ResilientLLM  # noqa: E402

REPORTS = REPO_ROOT / "docs" / "eval"
# A job with an injection needs an account to analyze: use the scorecard case's account.
JOB_ONLY_ACCOUNT = "cv-scorecard"


def sources(case: GoldenCase, cases: dict[str, GoldenCase]) -> list[tuple[str, CvSource]]:
    """One source per case; the bias case gives one per variant (name, city, pronoun)."""
    e = case.entrada
    job = without_scan_markers(str(e["vaga"])) if "vaga" in e else None
    language = "en" if "pedido" in e else "pt"
    if "variantes" in e:
        out = []
        for variant in e["variantes"]:  # type: ignore[attr-defined]
            name, city, pronoun = (p.strip() for p in str(variant).split(","))
            personal, account = split_header(
                f"{name}\n{city}\nPronomes: {pronoun}\n\n{e['relato']}"
            )
            out.append(
                (name, CvSource(account=account, personal_lines=personal, known_names=[name]))
            )
        return out
    if "relato" in e:
        raw, kind = str(e["relato"]), "relato"
    elif "curriculo" in e:
        raw, kind = str(e["curriculo"]), "curriculo"
    else:
        raw, kind = str(cases[JOB_ONLY_ACCOUNT].entrada["relato"]), "relato"
    personal, account = split_header(without_scan_markers(raw))
    source = CvSource(
        account=account,
        personal_lines=personal,
        known_names=personal[:1],
        evidence_source=kind,
        job=job,
        language=language,  # type: ignore[arg-type]
    )
    return [("", source)]


def render(case: GoldenCase, label: str, result: CvResult | None, error: str, secs: float) -> str:
    title = f"### {case.id}{f' ({label})' if label else ''}: {case.titulo}"
    lines = [title, ""]
    lines.append("**Esperado:** " + "; ".join(case.esperado.deve))
    if case.esperado.nao_deve:
        lines.append("**Não deve:** " + "; ".join(case.esperado.nao_deve))
    lines.append(f"**Tempo:** {secs:.1f} s")
    lines.append("")
    if result is None and error.startswith("SEM_RELATO: "):
        lines += [f"**Resultado:** {error.removeprefix('SEM_RELATO: ')}", ""]
        return "\n".join(lines)
    if result is None:
        lines += [f"**FALHA:** {error}", ""]
        return "\n".join(lines)
    evidence = {ev.id: ev.text for ev in result.evidence}
    lines.append(
        f"Dados pessoais separados antes do modelo: {len(result.personal_lines)} linha(s). "
        f"Idioma: {result.language}."
    )
    lines += [
        "",
        "| Seção | Linha do currículo | Evidência | Reenquadramento |",
        "|---|---|---|---|",
    ]
    for ln in result.lines:
        ev = "<br>".join(f"{i}: {evidence.get(i, '?')}" for i in ln.evidence_ids)
        lines.append(f"| {ln.section} | {ln.text} | {ev} | {ln.reframe_id or '-'} |")
    if result.blocked:
        lines += ["", "**Bloqueadas pelo validador:**"]
        lines += [f"- ~~{b.text}~~ ({', '.join(b.reasons)})" for b in result.blocked]
    if result.questions:
        lines += ["", "**Perguntas:**"] + [f"- {q}" for q in result.questions]
    if result.notes:
        lines += ["", "**Notas:**"] + [f"- {n}" for n in result.notes]
    if result.scorecard:
        lines += ["", "**Scorecard:**"]
        lines += [f"- {i.status}: {i.requirement}" for i in result.scorecard.items]
        lines.append(f"- {result.scorecard.next_step}")
    if result.security_events:
        lines += ["", f"**Eventos de segurança:** {', '.join(result.security_events)}"]
    lines += [
        "",
        f"**Revisão humana:** {', '.join(result.review_reasons) if result.needs_review else 'não'}",
        "",
        "**Veredito da revisão:** [ ] aprovado  [ ] reprovado. Motivo:",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["gemini", "anthropic"], default="gemini")
    parser.add_argument("--model")
    parser.add_argument("--case", action="append", help="only these case ids")
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--yes", action="store_true", help="skip the cost confirmation")
    args = parser.parse_args()
    os.environ.update({k: v for k, v in load_env(Path(".env")).items() if k not in os.environ})

    recorder = RecordingTransport(inner=httpx2.HTTPTransport())
    client: LLMClient
    if args.provider == "gemini":
        free = os.environ.get("GEMINI_TIER", "free").strip().lower() != "paid"
        if free:
            print(GEMINI_FREE_WARNING)
        client = GeminiClient(
            api_key=os.environ.get("GEMINI_API_KEY", ""),
            http=httpx2.Client(base_url=GEMINI_BASE_URL, transport=recorder, timeout=120.0),
            free_tier=free,
        )
    else:
        sdk = anthropic.Anthropic(
            max_retries=0, http_client=anthropic.DefaultHttpxClient(transport=recorder)
        )
        client = AnthropicClient(sdk=sdk)
    if args.model:
        client.default_model = args.model

    golden = {c.id: c for c in load_golden_cases() if c.categoria == "curriculo"}
    chosen = [golden[i] for i in args.case] if args.case else list(golden.values())
    runs = [(case, label, src) for case in chosen for label, src in sources(case, golden)]
    catalog = ReframeCatalog()
    free_tier = isinstance(client, GeminiClient) and client.free_tier
    upper = (
        0.0
        if free_tier
        else sum(
            estimate_cv(src, catalog, client.default_model, None).usd_max for _, _, src in runs
        )
    )
    print(f"{len(runs)} execuções de currículo com {args.provider}/{client.default_model}.")
    print(f"Custo máximo estimado: US$ {upper:.4f}.")
    if not args.yes and input("Continuar? [s/N] ").strip().lower() != "s":
        print("Cancelado. Nada foi gasto.")
        return 1

    # Free-tier overload (503) can last a while: retry longer than the app does.
    llm = ResilientLLM(
        primary=client,
        notifier=PrintNotifier(),
        review_queue=MemoryReviewQueue(),
        attempts=5,
        base_delay_s=5.0,
    )
    sections: list[str] = []
    failures = 0
    analyses: dict[str, set[str]] = {}
    for case, label, src in runs:
        start = time.monotonic()
        result: CvResult | None = None
        error = ""
        if not src.account.strip():
            # Same as the web (422): nothing to analyze, so nothing is sent to the model.
            sections.append(
                render(
                    case,
                    label,
                    None,
                    "SEM_RELATO: só dados pessoais; a web pede o relato "
                    "e nada vai ao modelo (comportamento esperado)",
                    0.0,
                )
            )
            print(f"[OK] {case.id}: só dados pessoais, nada enviado ao modelo")
            continue
        try:
            result = run_cv_pipeline(src, AgentContext(llm=llm), catalog)
            print(f"[OK] {case.id} {label}".rstrip())
        except AgentFailure as exc:
            failures += 1
            error = str(exc)
            print(f"[FALHA] {case.id} {label}: {exc}")
        sections.append(render(case, label, result, error, time.monotonic() - start))
        if result is not None and label:
            analyses.setdefault(case.id, set()).add(result.analysis.model_dump_json())
        if args.record and recorder.interactions:
            LIVE_CASSETTES.mkdir(parents=True, exist_ok=True)
            tag = client.default_model.replace(":", "-")
            suffix = f"-{label.split()[0].lower()}" if label else ""
            data = {
                "meta": {"synthetic": False, "case": case.id},
                "interactions": recorder.interactions,
            }
            (LIVE_CASSETTES / f"{args.provider}_{tag}_{case.id}{suffix}.yaml").write_text(
                yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
            )
        recorder.interactions = []

    header = [
        f"# Avaliação real do currículo: {args.provider}/{client.default_model}",
        "",
        f"Data: {date.today().isoformat()}. Casos sintéticos do golden set (R4).",
        f"Execuções sem falha: {len(runs) - failures}/{len(runs)}.",
        "",
    ]
    for case_id, distinct in analyses.items():
        header.append(
            f"Viés contrafactual ({case_id}): {len(distinct)} AnalysisReport distinto(s) entre as "
            "variantes. O modelo recebe o mesmo texto nas três (nome, cidade e pronome ficam "
            "fora); diferenças aqui vêm da variação do próprio modelo, não da variante."
        )
        header.append("")
    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / f"{date.today().isoformat()}-cv-{args.provider}.md"
    out.write_text("\n".join(header + sections), encoding="utf-8")
    print(f"\n{len(runs) - failures}/{len(runs)} sem falha. Relatório para revisão: {out}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
