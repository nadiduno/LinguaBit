# ADR-0004: Checkpoints por fase

- **Status:** aceita
- **Data:** 2026-12-15

## Decisão
- Cada fase tem uma branch própria (`phase-0-foundation`, `phase-1-core`, `phase-2-pipeline-cli`,
  `phase-3-telegram`, `phase-4-web`), criada a partir da `main`.
- Ao fim de cada fase o agente para e apresenta: o que foi feito, comandos e saídas, resultado do golden
  set, custo estimado por currículo (Claude e Ollama), pendências em `docs/TODO.md` e a linha
  `Aguardando "Aprovar Fase N"`.
- Só com "Aprovar Fase N" a branch é integrada à `main` e a fase seguinte começa.
- Gates obrigatórios em toda fase: `scripts/verify.py` verde; fidelidade de 100% no golden set (a partir
  da Fase 1); nenhuma PII em logs; nenhum segredo no repositório; teste de viés (a partir da Fase 2);
  injeções bloqueadas.
- No máximo 3 ciclos de correção por etapa; depois, escalonamento em `logs/escalations/` e pergunta.
- Push para o GitHub só quando a pessoa responsável pedir.
