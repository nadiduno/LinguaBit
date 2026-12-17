"""Command line (spec 1.5): ``linguabit chat`` and ``linguabit cv``.

Every LLM call shows its cost estimate first (R7). Failures are never silent: the person sees the
inclusive-language message and the case goes to the review queue.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from linguabit.agents.base import AgentContext, AgentFailure
from linguabit.agents.language import (
    ConversationInput,
    CorrectionInput,
    WelcomeInput,
    converse,
    correct,
    exercises,
    welcome,
)
from linguabit.career.catalog import ReframeCatalog
from linguabit.career.document import write_docx, write_txt
from linguabit.career.interview import run_interview
from linguabit.career.pipeline import CvResult, CvSource, run_cv_pipeline, source_from_file
from linguabit.llm.factory import LLMConfig, build_llm
from linguabit.llm.resilient import FileReviewQueue, PrintNotifier, ResilientLLM
from linguabit.pedagogy.error_log import ErrorLog
from linguabit.router import route

Ask = Callable[[str], str]
Tell = Callable[[str], None]
LANGS = ("pt", "es", "ar", "ht", "fr", "en")
EXIT_WORDS = {"sair", "tchau", "salir", "exit", "quit"}


def load_env(path: Path) -> dict[str, str]:
    """Minimal .env reader (KEY=VALUE lines); the process environment wins."""
    values: dict[str, str] = {}
    if path.exists():
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip()
    return {**values, **os.environ}


def default_llm(env: Mapping[str, str], tell: Tell) -> ResilientLLM:
    data_dir = Path(env.get("LINGUABIT_DATA_DIR") or "data")
    chain = build_llm(
        LLMConfig.from_env(env),
        PrintNotifier(printer=tell),
        FileReviewQueue(data_dir / "review_queue.jsonl"),
    )
    for warning in chain.warnings:
        tell(f"Aviso: {warning}")
    return chain.llm


# --- chat --------------------------------------------------------------------------------
def chat(llm: ResilientLLM, native: str, ask: Ask, tell: Tell) -> int:
    log = ErrorLog()
    learner = "cli"
    tell("Oi! Eu sou a Suze. Escreva sua mensagem. Para sair, escreva 'sair'.")
    while True:
        try:
            message = ask("> ").strip()
        except EOFError:
            break
        if not message or message.lower() in EXIT_WORDS:
            break
        r = route(message, native)
        ctx = AgentContext(llm=llm)
        try:
            if r.agent == "welcome":
                w = welcome(WelcomeInput(message=message, native_language=native), ctx)  # type: ignore[arg-type]
                tell(w.reply)
                tell(f"Próximo passo: {w.next_step}")
            elif r.agent == "neurolearning":
                ex = exercises(ctx, log, learner, native, "B1", message)  # type: ignore[arg-type]
                tell(ex.intro)
                for i, item in enumerate(ex.exercises, 1):
                    tell(f"{i}. {item.prompt}")
                tell(f"Dica: {ex.review_tip}")
            elif r.agent == "conversation":
                c = converse(
                    ConversationInput(
                        message=message,
                        native_language=native,  # type: ignore[arg-type]
                        topic="trabalho",
                        level="B1",
                    ),
                    ctx,
                )
                tell(c.reply)
                tell(c.follow_up_question)
            elif r.agent == "cv":
                tell("Para o currículo, use: linguabit cv --interview  (ou --input seu_arquivo)")
            elif r.agent == "delete_data":
                log.forget(learner)
                tell("Pronto: apaguei o registro desta conversa. Nada foi guardado no computador.")
            else:
                out = correct(
                    CorrectionInput(message=message, native_language=native),  # type: ignore[arg-type]
                    ctx,
                    log,
                    learner,
                )
                tell(out.acknowledgement)
                for fix in out.corrections:
                    tell(f"• {fix.original} → {fix.suggestion}: {fix.explanation}")
                tell(f"Próximo passo: {out.next_step}")
        except AgentFailure as exc:
            tell(exc.user_message)
    tell("Até logo! Você fez um bom trabalho hoje.")
    return 0


# --- cv ----------------------------------------------------------------------------------
def show_cv(result: CvResult, tell: Tell) -> None:
    tell("\nRascunho do currículo (revise antes de enviar a qualquer lugar):")
    for line in result.lines:
        tell(f"  [{line.section}] {line.text}  ({', '.join(line.evidence_ids)})")
    if result.blocked:
        tell("\nLinhas que NÃO entraram, porque não têm base no que você contou:")
        for b in result.blocked:
            tell(f"  - {b.text}  [{', '.join(b.reasons)}]")
    for note in result.notes:
        tell(f"\n{note}")
    if result.questions:
        tell("\nPerguntas para deixar o currículo mais forte:")
        for q in result.questions:
            tell(f"  - {q}")
    if result.scorecard is not None:
        tell("\nComparação com a vaga:")
        for item in result.scorecard.items:
            tell(f"  [{item.status}] {item.requirement}")
        tell(result.scorecard.next_step)
    if result.needs_review:
        tell("\nUma pessoa da equipe vai revisar este currículo antes de ele ficar pronto.")


def cv(args: argparse.Namespace, llm: ResilientLLM, ask: Ask, tell: Tell) -> int:
    job = Path(args.job).read_text(encoding="utf-8") if args.job else None
    if args.interview:
        record = run_interview(ask, tell)
        if not record.confirmado_pela_pessoa:
            return 1
        source = CvSource(
            account=record.account(), evidence_source="entrevista", job=job, language=args.lang
        )
    elif args.input:
        source = source_from_file(Path(args.input), job=job, language=args.lang)
    else:
        tell("Use --input <arquivo> ou --interview.")
        return 2
    try:
        result = run_cv_pipeline(source, AgentContext(llm=llm), ReframeCatalog())
    except AgentFailure as exc:
        tell(exc.user_message)
        return 1
    show_cv(result, tell)
    out = Path(args.out)
    docx_path = write_docx(result, out / "curriculo.docx")
    txt_path = write_txt(result, out / "curriculo.txt")
    tell(f"\nArquivos salvos (só neste computador): {docx_path} e {txt_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="linguabit", description="LinguaBit: idioma e carreira")
    sub = parser.add_subparsers(dest="command", required=True)
    p_chat = sub.add_parser("chat", help="conversar com os agentes de idioma")
    p_chat.add_argument("--lang", choices=LANGS, default="es", help="língua materna")
    p_cv = sub.add_parser("cv", help="montar um currículo fiel")
    source = p_cv.add_mutually_exclusive_group()
    source.add_argument("--input", help="currículo em PDF, DOCX ou TXT")
    source.add_argument("--interview", action="store_true", help="Entrevista Guiada")
    p_cv.add_argument("--job", help="arquivo de texto com a vaga")
    p_cv.add_argument("--lang", choices=("pt", "en"), default="pt")
    p_cv.add_argument("--out", default=str(Path("data") / "out"))
    return parser


def main(
    argv: Sequence[str] | None = None,
    llm: ResilientLLM | None = None,
    ask: Ask = input,
    tell: Tell = print,
) -> int:
    args = build_parser().parse_args(argv)
    llm = llm or default_llm(load_env(Path(".env")), tell)
    if args.command == "chat":
        return chat(llm, args.lang, ask, tell)
    return cv(args, llm, ask, tell)


if __name__ == "__main__":
    sys.exit(main())
