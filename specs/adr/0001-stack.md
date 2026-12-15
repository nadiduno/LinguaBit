# ADR-0001: Stack técnica

- **Status:** aceita
- **Data:** 2026-12-15

## Contexto
Projeto local-first, desenvolvido em Windows (10 Home, PowerShell 5.1) por uma equipe pequena, com público
de baixa conectividade. Precisamos de validação forte de dados (fidelidade do currículo) e de testes sem rede.

## Decisão
- **Linguagem:** Python 3.11, fixado em `.python-version` e gerenciado pelo `uv` (lockfile `uv.lock`).
  O Python 3.14 do sistema não é usado: o `faster-whisper` (Fase 3) depende de `ctranslate2`, que costuma
  demorar a publicar wheels para versões novas.
- **Modelos de dados:** Pydantic v2 em todas as entradas e saídas de agentes (D5).
- **Qualidade:** `ruff` (lint e formatação), `mypy --strict`, `pytest`.
- **Segredos:** `detect-secrets` no pre-commit e no `scripts/verify.py`, com baseline versionada.
- **Bot (Fase 3):** processo Python próprio, long polling em `getUpdates` com `timeout=30` (D3).
- **Áudio (Fase 3):** `faster-whisper` local, modelo `small` em CPU (D7).
- **Currículo (Fase 2):** CLI `linguabit cv`; DOCX gerado com `python-docx` (coluna única, sem tabelas).
- **Web (Fase 4, só após aprovação):** FastAPI + React + TypeScript + Tailwind.
- **Orquestração:** Python simples. CrewAI não entra, salvo novo ADR.

## Consequências
- Scripts não podem usar `&&` (PowerShell 5.1); preferir scripts Python chamados com `uv run`.
- Toda dependência nova passa pelo `uv add` e fica fixada no lockfile.
