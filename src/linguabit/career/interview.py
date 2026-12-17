"""Minimal Guided Interview (brain/INTERVIEW_GUIDE.md, profile J1).

A fixed script, one short open question at a time, no LLM: the questions never suggest answers
and never touch protected topics (R5). Only the person's own answers become evidence. The account
goes on to the resume pipeline only after the person confirms the summary (R3).
"""

from __future__ import annotations

from collections.abc import Callable

from pydantic import BaseModel, Field

from linguabit.career.evidence import EvidenceMap

STOP_WORDS = {"parar", "pausa", "sair", "depois"}
YES = {"s", "sim", "si", "sí", "yes", "y", "wi", "oui"}

OPENING = (
    "Vamos conversar sobre o que você já fez. Não existe resposta errada. Pode ser trabalho com "
    "carteira, sem carteira, voluntário ou em casa. Para parar a qualquer momento, escreva 'parar'."
)
OBJECTIVE_Q = "Que tipo de trabalho você está procurando agora?"
ACTIVITY_QS: tuple[tuple[str, str], ...] = (
    ("descricao_original", "Me conta um trabalho ou atividade que você fez, aqui ou no seu país."),
    ("local_periodo", "Onde foi e por quanto tempo, mais ou menos?"),
    ("tarefas", "O que você fazia num dia normal?"),
    ("exemplo", "Me conta uma vez em que algo deu certo por causa de você."),
    (
        "evidencias_possiveis",
        "Alguém pode confirmar isso? Pode ser um caderno, foto, mensagem ou uma pessoa.",
    ),
)
MORE_Q = "Quer contar outra atividade? (s/n)"
STUDY_Q = "Você estudou ou fez algum curso? Pode ser curto ou on-line."
LANG_Q = "Quais línguas você fala? Em qual você se sente mais à vontade?"
CONFIRM_Q = "Ficou certo? Posso usar isso para montar o currículo? (s/n)"
MAX_ACTIVITIES = 5


class Activity(BaseModel):
    descricao_original: str = ""
    local_periodo: str = ""
    tarefas: str = ""
    exemplo: str = ""
    evidencias_possiveis: str = ""


class InterviewRecord(BaseModel):
    objetivo: str = ""
    atividades: list[Activity] = Field(default_factory=list)
    formacao: str = ""
    linguas: str = ""
    confirmado_pela_pessoa: bool = False
    interrompida: bool = False

    def answers(self) -> list[str]:
        out = [self.objetivo]
        for a in self.atividades:
            out.extend(
                [
                    a.descricao_original,
                    a.local_periodo,
                    a.tarefas,
                    a.exemplo,
                    a.evidencias_possiveis,
                ]
            )
        out.extend([self.formacao, self.linguas])
        return [x.strip() for x in out if x and x.strip()]

    def account(self) -> str:
        """The person's own words, one answer per line: the input of the Evidence Map."""
        return "\n".join(a if a.endswith((".", "!", "?")) else a + "." for a in self.answers())

    def evidence(self) -> EvidenceMap:
        return EvidenceMap.from_text(self.account(), source="entrevista")

    def summary(self) -> str:
        lines = ["Resumo com as suas palavras:"]
        if self.objetivo:
            lines.append(f"- Objetivo: {self.objetivo}")
        for i, a in enumerate(self.atividades, 1):
            lines.append(f"- Atividade {i}: {a.descricao_original}")
            for value in (a.local_periodo, a.tarefas, a.exemplo):
                if value:
                    lines.append(f"  · {value}")
        if self.formacao:
            lines.append(f"- Estudos: {self.formacao}")
        if self.linguas:
            lines.append(f"- Línguas: {self.linguas}")
        return "\n".join(lines)


class _Stop(Exception):
    pass


def run_interview(ask: Callable[[str], str], tell: Callable[[str], None]) -> InterviewRecord:
    record = InterviewRecord()

    def q(question: str) -> str:
        answer = ask(question).strip()
        if answer.lower() in STOP_WORDS:
            raise _Stop
        return answer

    tell(OPENING)
    try:
        record.objetivo = q(OBJECTIVE_Q)
        while len(record.atividades) < MAX_ACTIVITIES:
            activity = Activity()
            for field_name, question in ACTIVITY_QS:
                setattr(activity, field_name, q(question))
            record.atividades.append(activity)
            if q(MORE_Q).lower() not in YES:
                break
        record.formacao = q(STUDY_Q)
        record.linguas = q(LANG_Q)
    except _Stop:
        record.interrompida = True
        tell("Tudo bem, paramos aqui. O que você contou até agora fica guardado.")
        return record

    tell(record.summary())
    record.confirmado_pela_pessoa = ask(CONFIRM_Q).strip().lower() in YES
    if not record.confirmado_pela_pessoa:
        tell("Sem problema. Nada vai para o currículo até você confirmar.")
    return record
