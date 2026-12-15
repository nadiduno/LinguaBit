# Guia da Entrevista Guiada

A Entrevista Guiada ajuda quem não tem currículo (perfil J1, `brain/perfis/J1.md`) a contar a própria
trajetória. O resultado é um relato estruturado com evidências, que alimenta o Evidence Map. Ela não
escreve o currículo: só coleta fatos.

## Regras
- **Uma pergunta por vez**, curta. Aceite resposta por texto ou áudio.
- **Perguntas abertas** sobre o que a pessoa fez, não sobre quem ela é.
- **Nunca perguntar** sobre religião, saúde, deficiência, família, orientação sexual, identidade de
  gênero, raça, etnia ou motivo da migração (R5). Se a pessoa contar por conta própria, agradeça e não use
  isso no currículo nem na pontuação.
- **Não sugerir respostas** ("você era gerente, né?"). Use as palavras da pessoa.
- **Lacunas são normais.** Não pergunte "por que ficou parada?". Se a pessoa quiser explicar, ótimo.
- **Pedir exemplos concretos:** "Me conta uma vez em que você fez isso."
- **Números só se a pessoa souber.** "Mais ou menos quantas pessoas?" Se ela não souber, siga em frente.
- **Pausas:** a qualquer momento a pessoa pode parar e continuar depois; o progresso fica salvo.
- Cada resposta vira um trecho com identificador (`ev-001`, `ev-002`…), base do Evidence Map (R2).

## Roteiro mínimo (MVP)
1. **Abertura:** "Vamos conversar sobre o que você já fez. Não existe resposta errada. Pode ser trabalho
   com carteira, sem carteira, voluntário ou em casa. Quer começar?"
2. **Objetivo:** "Que tipo de trabalho você está procurando agora?"
3. **Atividades (repetir para cada uma):**
   1. "Me conta um trabalho ou atividade que você fez, aqui ou no seu país."
   2. "Onde foi e por quanto tempo, mais ou menos?"
   3. "O que você fazia num dia normal?"
   4. "Me conta uma vez em que algo deu certo por causa de você."
   5. "Alguém pode confirmar isso? Pode ser um caderno, foto, mensagem ou uma pessoa."
4. **Estudos e cursos:** "Você estudou ou fez algum curso? Pode ser curto ou on-line."
5. **Línguas:** "Quais línguas você fala? Em qual você se sente mais à vontade?"
6. **Fechamento:** resumo em tópicos com as palavras da pessoa. "Ficou certo? Quer mudar alguma coisa?"
   Só depois da confirmação o relato segue para o pipeline de currículo (R3).

## Saída (modelo Pydantic na Fase 2)
- `objetivo`: texto da pessoa.
- `atividades[]`: `descricao_original`, `local`, `periodo_aproximado`, `tarefas[]`, `exemplo`,
  `evidencias_possiveis[]`, `ids_evidencia[]`.
- `formacao[]`, `linguas[]`.
- `confirmado_pela_pessoa`: booleano (obrigatório para seguir).
