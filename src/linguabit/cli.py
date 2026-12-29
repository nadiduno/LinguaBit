"""Command line (spec 1.5): ``linguabit chat``, ``cv``, ``bot`` and ``admin invite|costs``.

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
from linguabit.bot.app import Bot
from linguabit.bot.audio import FasterWhisperTranscriber
from linguabit.bot.polling import run_polling
from linguabit.bot.store import CostLedger, DataLayout, InviteStore, MemberStore, sweep_audio
from linguabit.bot.telegram_api import TelegramAPI
from linguabit.bot.voice import GEMINI_TTS_MODEL, GEMINI_TTS_VOICE, GeminiSpeaker
from linguabit.career.catalog import ReframeCatalog
from linguabit.career.document import write_docx, write_txt
from linguabit.career.interview import run_interview
from linguabit.career.pipeline import CvResult, CvSource, run_cv_pipeline, source_from_file
from linguabit.llm.factory import ConfigError, LLMConfig, build_llm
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


# --- bot and admin -------------------------------------------------------------------------
def data_layout(env: Mapping[str, str]) -> DataLayout:
    return DataLayout(Path(env.get("LINGUABIT_DATA_DIR") or "data"))


def pseudonym_key(env: Mapping[str, str], tell: Tell) -> bytes | None:
    key = env.get("LINGUABIT_PSEUDONYM_KEY", "").encode("utf-8")
    if len(key) < 16:
        tell(
            "Defina LINGUABIT_PSEUDONYM_KEY no .env (pelo menos 16 caracteres aleatórios). "
            'Para gerar uma: uv run python -c "import secrets; print(secrets.token_hex(32))"'
        )
        return None
    return key


def admin(args: argparse.Namespace, env: Mapping[str, str], tell: Tell) -> int:
    layout = data_layout(env)
    if args.action == "invite":
        code = InviteStore(layout).create()
        tell(f"Convite: {code}")
        tell("Mande este código à pessoa por um canal seu (o sistema não envia nada, R3).")
        tell(f"Ela abre o bot no Telegram e escreve:  /start {code}")
        tell("Vale por 7 dias e só uma vez. Nada liga o convite à pessoa depois de usado.")
        return 0
    ledger = CostLedger(layout, printer=tell)
    s = ledger.summary(days=args.days)
    tell(f"Últimos {s['days']} dias: {s['calls']} chamadas, {s['people']} pessoas.")
    tell(f"Custo máximo estimado: US$ {s['usd_max']:.4f}")
    for provider, usd in sorted(s["by_provider"].items()):
        tell(f"  {provider}: US$ {usd:.4f}")
    tell(f"Pessoas na lista de acesso: {len(MemberStore(layout))}")
    tell(f"Convites ainda válidos: {InviteStore(layout).pending()}")
    return 0


def voice_speaker(env: Mapping[str, str], tell: Tell) -> GeminiSpeaker | None:
    """Gemini TTS for voice replies (ADR-0010): free tier only, off with VOICE_REPLIES=off."""
    if env.get("VOICE_REPLIES", "").strip().lower() == "off":
        return None
    key = env.get("GEMINI_API_KEY", "")
    if not key:
        tell("Respostas em áudio desligadas: falta GEMINI_API_KEY (ADR-0010).")
        return None
    if env.get("GEMINI_TIER", "").strip().lower() == "paid":
        tell("Respostas em áudio desligadas: o preço do Gemini TTS pago ainda não está cadastrado.")
        return None
    return GeminiSpeaker(
        api_key=key,
        model=env.get("GEMINI_TTS_MODEL") or GEMINI_TTS_MODEL,
        voice=env.get("GEMINI_TTS_VOICE") or GEMINI_TTS_VOICE,
    )


def run_bot(env: Mapping[str, str], tell: Tell, llm: ResilientLLM | None = None) -> int:
    token = env.get("TELEGRAM_BOT_TOKEN", "")
    key = pseudonym_key(env, tell)
    if not token:
        tell("Defina TELEGRAM_BOT_TOKEN no .env (use um bot de testes, D11).")
        return 2
    if key is None:
        return 2
    hosting = env.get("LINGUABIT_HOSTING", "").strip().lower() or "local"
    if hosting not in ("local", "cloud"):
        tell("LINGUABIT_HOSTING deve ser local ou cloud (muda o aviso de privacidade).")
        return 2
    layout = data_layout(env)
    ledger = CostLedger(layout, printer=tell)
    if llm is None:
        chain = build_llm(LLMConfig.from_env(env), ledger, FileReviewQueue(layout.review_queue))
        for warning in chain.warnings:
            tell(f"Aviso: {warning}")
        llm = chain.llm
    removed = sweep_audio(layout) + ledger.prune()
    if removed:
        tell(f"Limpeza de retenção: {removed} itens antigos apagados.")
    api = TelegramAPI(token)
    speaker = voice_speaker(env, tell)
    bot = Bot(
        layout=layout,
        llm=llm,
        pseudonym_key=key,
        send=api.send_message,
        download=api.download,
        typing=api.send_typing,
        speaker=speaker,
        send_voice=api.send_voice,
        cloud=hosting == "cloud",
        transcriber=FasterWhisperTranscriber(model_size=env.get("WHISPER_MODEL") or "small"),
        ledger=ledger,
    )
    tell("LinguaBit no Telegram: ligado. Ctrl+C para desligar.")
    try:
        run_polling(api, bot, layout, log=tell)
    except KeyboardInterrupt:
        tell("Desligado.")
    return 0


WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"


def run_web(env: Mapping[str, str], port: int, tell: Tell, llm: ResilientLLM | None = None) -> int:
    import uvicorn

    from linguabit.web.api import create_app

    if not (WEB_DIST / "index.html").is_file():
        tell("A interface ainda não foi compilada. Rode: cd web ; npm ci ; npm run build")
        return 2
    layout = data_layout(env)
    config = LLMConfig.from_env(env)
    app = create_app(
        llm or default_llm(env, tell),
        static_dir=WEB_DIST,
        review_queue_path=layout.review_queue,
        model=config.default_model,
        secondary_model=config.secondary_model,
    )
    tell(f"LinguaBit web: http://127.0.0.1:{port}  (só neste computador; Ctrl+C desliga)")
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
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
    sub.add_parser("bot", help="ligar o bot do Telegram (long polling)")
    p_web = sub.add_parser("web", help="interface web local (só 127.0.0.1)")
    p_web.add_argument("--port", type=int, default=8765)
    p_admin = sub.add_parser("admin", help="convites e custos")
    admin_sub = p_admin.add_subparsers(dest="action", required=True)
    admin_sub.add_parser("invite", help="criar um convite de uso único")
    p_costs = admin_sub.add_parser("costs", help="custos estimados")
    p_costs.add_argument("--days", type=int, default=30)
    return parser


def main(
    argv: Sequence[str] | None = None,
    llm: ResilientLLM | None = None,
    ask: Ask = input,
    tell: Tell = print,
) -> int:
    args = build_parser().parse_args(argv)
    env = load_env(Path(".env"))
    try:
        return _dispatch(args, env, llm, ask, tell)
    except ConfigError as exc:  # invalid provider configuration (e.g. missing key)
        tell(str(exc))
        return 2


def _dispatch(
    args: argparse.Namespace, env: Mapping[str, str], llm: ResilientLLM | None, ask: Ask, tell: Tell
) -> int:
    if args.command == "admin":
        return admin(args, env, tell)
    if args.command == "bot":
        return run_bot(env, tell, llm)
    if args.command == "web":
        return run_web(env, args.port, tell, llm)
    llm = llm or default_llm(env, tell)
    if args.command == "chat":
        return chat(llm, args.lang, ask, tell)
    return cv(args, llm, ask, tell)


if __name__ == "__main__":
    sys.exit(main())
