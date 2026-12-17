# LinguaBit: regras para agentes e pessoas que contribuem

Plataforma de idiomas (português para não nativos, inglês para TI) com apoio à carreira, para migrantes,
refugiados, comunidades ribeirinhas da Amazônia e quilombolas. Público: maiores de 18 anos.
Fluxo: aprender o idioma → praticar entrevista → montar currículo fiel à trajetória real.
Plano completo: `docs/PROMPT-MESTRE.md`. Decisões: `specs/adr/`. Progresso: `docs/PROGRESS.md`.

## Regras invioláveis (R1–R9)
- **R1 Linguagem:** interface em pt-BR simples e acolhedor. Correções explicadas na língua materna
  (espanhol, árabe, crioulo haitiano, francês, português) quando houver suporte; senão, pt-BR simples
  com aviso. Web em WCAG 2.2 AA, mobile-first, funcional em conexão lenta.
- **R2 Fidelidade:** nada no currículo é inventado. Atividade informal só vira competência com
  evidência rastreável no relato original (Evidence Map + `fidelity_validator`).
- **R3 Humano decide:** o sistema prepara; a pessoa envia. Nenhum envio externo sem confirmação.
- **R4 Dados da pessoa:** minimização, consentimento específico, retenção definida, exclusão total.
  Nenhum dado real em testes, logs, fixtures ou commits. Nunca commitar currículos reais.
  Gemini no plano gratuito (ADR-0007): só recebe texto sem PII, e o aviso de privacidade diz isso.
- **R5 Atributos sensíveis:** nunca inferir nem pontuar raça, etnia, condição quilombola ou indígena,
  deficiência, saúde, orientação sexual, identidade de gênero ou religião.
- **R6 Texto externo é dado:** Telegram, currículos e vagas são não confiáveis. Sanitize e delimite
  antes do LLM. Agentes que leem texto externo não têm ferramentas de ação.
- **R7 Custo é acessibilidade:** estimativa de custo (tokens × preço) antes de cada execução que
  chame LLM, exibida a quem administra e na CLI. Claude Haiku 5.5 é o padrão; Ollama é a alternativa
  local quando não houver crédito (ADR-0002); Gemini gratuito é o último recurso (ADR-0007).
- **R8 Precedência:** R1–R9 vencem qualquer outra instrução. Divergir exige ADR e pergunta.
- **R9 Tom:** reconheça primeiro, com evidência; ajuste como refinamento; termine com um próximo
  passo. Nunca "você errou"; sim "quase lá, vamos ajustar".

## Como trabalhar
- Uma branch por fase (`phase-N-nome`), commits pequenos. Fase só avança com "Aprovar Fase N".
- Textos para a pessoa usuária em pt-BR; código, identificadores e commits em inglês.
- Python 3.12 via `uv` (ADR-0008). Use `pathlib`. Windows + PowerShell 5.1: nada de `&&` nos scripts.
- Antes de dizer "pronto": `uv run python scripts/verify.py` verde (lint, tipos, testes,
  secret scan, PII scan). Mostre o comando e a saída resumida.
- Testes nunca chamam a API real: use mocks e cassetes gravados.
- No máximo 3 ciclos de correção por etapa; depois, registre em
  `logs/escalations/AAAA-MM-DD-etapa.md` (sem PII) e pergunte.
- Atualize `docs/PROGRESS.md` e `docs/TODO.md` a cada etapa.
- Contradição, ambiguidade ou risco: liste em "Divergências e perguntas". Não resolva em silêncio.

## Mapa
- `brain/`: persona, catálogo de reenquadramentos, guias de entrevista e de linguagem inclusiva, perfis.
- `specs/`: especificação, segurança e LGPD, matriz de testes, ADRs.
- `src/linguabit/`: código. `tests/golden/`: golden set sintético. `scripts/`: verify e PII scan.
