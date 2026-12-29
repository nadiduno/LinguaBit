"""Every text the bot shows a person (pt-BR, brain/INCLUSIVE_LANGUAGE_GUIDE.md)."""

from __future__ import annotations

from collections.abc import Sequence

# --- access and consent -------------------------------------------------------------------
NOT_INVITED = "Oi! O LinguaBit ainda está em fase de testes e funciona só com convite."
INVALID_INVITE = (
    "Não encontrei esse convite. Ele pode já ter sido usado. "
    "Peça um novo convite para a pessoa que te apresentou o LinguaBit."
)
ASK_ADULT = (
    "Oi! Eu sou a Suze, do LinguaBit. Antes de começar: você tem 18 anos ou mais? "
    "Responda sim ou não."
)
NOT_ADULT = (
    "Obrigada por contar. Por enquanto o LinguaBit é só para pessoas adultas. "
    "Não guardei nenhum dado seu."
)
_PII_REMOVED = "depois que eu tiro nomes, documentos, telefones, e-mails e endereços"
_PROVIDER_NAMES = {
    "anthropic": "a Anthropic (empresa nos EUA)",
    "gemini": "o Google Gemini (empresa nos EUA)",
    "ollama": "um modelo que roda neste computador",
}
_GEMINI_FREE = (
    "No Google Gemini gratuito, o Google pode usar o texto para melhorar os modelos dele e "
    "pessoas da equipe do Google podem ler. O LinguaBit ainda está em teste e busca apoio para "
    "não precisar disso."
)


def consent(providers: Sequence[str], gemini_free: bool, voice: bool, cloud: bool = False) -> str:
    """Privacy notice built from the configured chain, so it never names the wrong provider
    (R4; ADR-0007, ADR-0010). ``providers`` in the order they are tried. ``cloud``: the bot runs
    on a rented server (ADR-0011), so the notice cannot say that the audio stays here."""
    names = [
        "um modelo que roda no nosso servidor"
        if cloud and p == "ollama"
        else _PROVIDER_NAMES.get(p, p)
        for p in providers
    ]
    lines = [
        "Como o LinguaBit cuida dos seus dados:",
        "",
        "• Guardo: sua língua materna, o que você estuda, se você aceitou estas regras e os tipos "
        'de erro que mais aparecem (por exemplo, "conjugação"). Não guardo o texto das suas '
        "mensagens.",
    ]
    if names:
        lines.append(f"• Para responder, sua mensagem vai para {names[0]} {_PII_REMOVED}.")
    if len(names) > 1:
        rest = " e, depois, ".join(names[1:])
        lines.append(f"• Se isso falhar, a mensagem (também sem esses dados) pode ir para {rest}.")
    if "gemini" in providers and gemini_free:
        lines.append(f"• {_GEMINI_FREE}")
    if cloud:
        lines.append(
            "• O LinguaBit funciona em um servidor alugado na internet (nuvem). O que eu guardo fica nele."
        )
        lines.append(
            "• Áudio: é transcrito nesse servidor e apagado logo depois. Não mando o áudio para outra empresa."
        )
    else:
        lines.append(
            "• Áudio: é transcrito neste computador e apagado logo depois. O áudio não sai daqui."
        )
    if voice:
        lines.append(
            "• Quando você manda áudio, eu também respondo em áudio: o texto da minha resposta, "
            "sem nomes e outros dados pessoais, vai para o Google Gemini gratuito, que o "
            "transforma em voz. Para desligar, digite /voz."
        )
    lines += [
        "• Você pode apagar tudo quando quiser com /apagar_meus_dados.",
        "",
        "Você aceita? Responda sim ou não.",
    ]
    return "\n".join(lines)


CONSENT_DECLINED = (
    "Tudo bem, respeito sua escolha. Não guardei nenhum dado seu. "
    "Se mudar de ideia, peça um novo convite."
)
ASK_YES_NO = "Responda só sim ou não, por favor."
ASK_LANGUAGE = """Qual é a sua língua materna? Responda com o número:
1. Español
2. العربية (árabe)
3. Kreyòl ayisyen
4. Français
5. Português
6. English"""
LANGUAGE_RETRY = "Não entendi. Responda com um número de 1 a 6, por favor."
ASK_TARGET = """O que você quer estudar? Responda com o número:
1. Português
2. Inglês para TI (English for IT)"""
TARGET_RETRY = "Não entendi. Responda 1 (português) ou 2 (inglês), por favor."
READY = (
    "Pronto! Pode me escrever ou mandar um áudio em português. "
    "Eu acolho, ajusto com carinho e explico na sua língua. "
    "Digite /ajuda para ver o que posso fazer."
)
READY_EN = (
    "Pronto! Pode me escrever ou mandar um áudio em inglês. "
    "Eu acolho, ajusto com carinho e explico na sua língua. "
    "Para voltar ao português, digite /idioma. Digite /ajuda para ver o que posso fazer."
)
HELP = """O que eu faço:
• Converso com você em português ou em inglês e ajusto até 2 coisas por mensagem, explicando na sua língua.
• Se você pedir, preparo exercícios curtos.
• Você pode mandar áudio de até 2 minutos.

Comandos:
/ajuda: esta mensagem
/idioma: escolher o que estudar (português ou inglês)
/voz: ligar ou desligar minhas respostas em áudio quando você manda áudio
/apagar_meus_dados: apaga tudo o que guardei sobre você"""


VOICE_ON = (
    "Combinado: quando você mandar áudio, eu também respondo em áudio. Para desligar, digite /voz."
)
VOICE_OFF = "Combinado: vou responder só por escrito. Para voltar ao áudio, digite /voz."


def next_step_label(target_language: str) -> str:
    return "Next step:" if target_language == "en" else "Próximo passo:"


def ready(target_language: str) -> str:
    return READY_EN if target_language == "en" else READY


# --- deletion -----------------------------------------------------------------------------
ERASE_CONFIRM = (
    "Vou apagar tudo o que guardei sobre você, e você sai da lista de acesso. "
    "Para confirmar, escreva: APAGAR. Para cancelar, escreva qualquer outra coisa."
)
ERASE_CANCELLED = "Tudo bem, não apaguei nada. Vamos continuar?"
ERASE_DONE = "Pronto. Apaguei todos os seus dados. Se quiser voltar, é só mandar /start."
ERASE_WORD = "APAGAR"

# --- system -------------------------------------------------------------------------------
UNKNOWN_COMMAND = "Não conheço esse comando. Digite /ajuda para ver o que posso fazer."
RETRYING = "Estou demorando um pouquinho para responder. Já estou tentando de novo."
RETRYING_EN = "I'm taking a little longer to answer. I'm already trying again."


def retrying(target_language: str) -> str:
    return RETRYING_EN if target_language == "en" else RETRYING


WAS_OFFLINE = (
    "Desculpe a demora: o LinguaBit estava desligado. Já estou respondendo suas mensagens."
)
CV_NOT_HERE = (
    "Que bom que você quer trabalhar no currículo! Por enquanto ele é montado junto com a "
    "equipe do LinguaBit, fora do Telegram. Fale com a pessoa que te convidou."
)
UNSUPPORTED_MESSAGE = "Por enquanto eu entendo só texto e áudio. Pode escrever ou gravar?"

# --- audio --------------------------------------------------------------------------------
AUDIO_TOO_BIG = "Seu áudio passou de 2 minutos (ou 5 MB). Pode mandar em partes menores?"
AUDIO_BAD_FORMAT = (
    "Não consegui abrir esse áudio. Pode gravar de novo pelo botão de microfone do Telegram?"
)
AUDIO_UNAVAILABLE = "Não consegui ouvir áudios agora. Pode escrever a mensagem? Já avisei a equipe."


def audio_heard(transcript: str, language: str = "pt") -> str:
    """Shown before the answer when the transcript is probably right but not certain."""
    if language == "en":
        return f'I heard: "{transcript}"'
    return f'Eu ouvi: "{transcript}"'


def audio_unclear(transcript: str, language: str = "pt") -> str:
    # Part of the conversation, so it follows the study language (English learners talk in English).
    if language == "en":
        return f'I understood only part of it. Did you say: "{transcript}"? If not, you can repeat or type it.'
    return f'Entendi só uma parte. Você disse: "{transcript}"? Se não, pode repetir ou escrever?'
