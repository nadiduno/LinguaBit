# Progresso

## Fase 0: Fundação (branch `phase-0-foundation`)
**Status:** concluída, aguardando "Aprovar Fase 0" (2026-12-15)

### Feito
- Repositório: branch `mai` renomeada para `main`; `doc/` movida para `docs/`; `src/mcp_telegram/`,
  `src/agents/` e `src/storage/` movidas para `src/linguabit/`; `.claude/skills/linguabit-orchestrator/` removida.
- Ambiente: `uv` 0.13.15 e Python 3.11.18 (`.python-version`, `pyproject.toml`, `uv.lock`).
- Git: identidade local configurada (`nadiduno`); branches `main` e `phase-0-foundation` enviadas ao GitHub.
- Persona: a assistente se chama **Suze** (`brain/persona-base.md`).
- Regras: `AGENTS.md` (R1–R9, R7 com a redação do ADR-0002) e `CLAUDE.md`.
- `brain/`: `persona-base.md`, `REENQUADRAMENTOS.md` (32 pares), `INTERVIEW_GUIDE.md`,
  `INCLUSIVE_LANGUAGE_GUIDE.md`, `perfis/J1.md`.
- `specs/`: `FEATURE_AND_API_SPEC.md` (com normalização de números e datas), `SECURITY_AND_LGPD.md` (com PII
  Round-Trip), `TEST_MATRIX.md`, ADRs 0001 a 0005.
- Segurança: `.gitignore` (bloqueia `.env`, dados, currículos e áudios), `.env.example`, `.secrets.baseline`,
  `.pre-commit-config.yaml` (detect-secrets, PII scan, ruff; hooks locais).
- `scripts/verify.py` (lint, formatação, tipos, testes, secret scan, PII scan) e `scripts/pii_scan.py`.
- Golden set sintético: 27 casos (12 de idioma, 15 de currículo).

### Evidência
`uv run python scripts/verify.py` → `verify: GREEN`, 14 testes, 27 casos, 32 pares.
