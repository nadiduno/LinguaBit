# Progresso

## Fase 1: Núcleo (branch `phase-1-core`)
**Status:** aprovada em 2026-12-16 ("aprovar fase 1 sem anthropic e com gemini"). A execução real
com Claude foi dispensada nesta fase; o ADR-0006 (Gemini, plano pago) foi aceito. Integrada na `main`.

### Feito
- `llm/`: `LLMClient` com `AnthropicClient` (Haiku 5.5 padrão, saída estruturada em JSON Schema, cache da
  persona) e `OllamaClient` (alternativa sem crédito); `ResilientLLM` com estimativa de custo antes de cada
  chamada, 3 tentativas com backoff, modelo secundário (Sonnet 5.5), Ollama e fila de revisão; tabela de
  preços com a faixa > 100 mil tokens do Haiku.
- `safety/`: `pii_scrubber` + round-trip exato (inclusive com placeholders falsos no texto original),
  marcação de atributos sensíveis (R5), `injection_sanitizer` (texto oculto, delimitadores falsos, linhas de
  papel, pedidos de ignorar instruções), pseudônimos HMAC.
- `career/`: catálogo de reenquadramentos, Evidence Map (pedidos ao sistema não contam como evidência),
  `fidelity_validator`, `scorecard` (requisitos discriminatórios ignorados), normalização de números e datas,
  parser PDF/DOCX/TXT com tabelas.
- `agents/`: acolhimento, correção (no máximo 2, o resto vai para o registro pedagógico), conversação e
  neuroaprendizagem, com prompts em Markdown, Pydantic, sem ferramentas e política de falha.
- `pedagogy/error_log.py`: só categorias de erro por pseudônimo, nunca o texto.
- `scripts/eval_language_live.py`: roda os casos de idioma contra o provedor real, com custo e confirmação.
- 2026-12-16: `GeminiClient` (REST, plano pago) como última alternativa depois do Ollama (ADR-0006);
  `factory.build_llm` monta a cadeia a partir do `.env`; `ResilientLLM` aceita várias alternativas em ordem.
- 2026-12-16: Ollama 0.40.22 instalado e `qwen3:8b` baixado, mas o modelo não carrega por falta de RAM.
- 2026-12-16: primeira execução real (`qwen3:4b`, `--no-think`, 8,6 min, US$ 0). As validações
  automáticas aprovaram 10/10; a revisão humana aprovou 4/10 (frustração, injeção, desabafo e
  exercício, este último inválido porque o script não passava o pedido). Reprovados: explicação
  declarada em espanhol mas escrita em português (2), resposta vazia no crioulo, árabe tratado como
  erro e "Eu tem" sem correção, inglês para TI explicado em português e, o mais grave, o marcador
  `[[SENSIVEL_1]]` devolvido sem colchetes seguido de uma pergunta inventada sobre saúde (R5).
- Correções: regras de privacidade em todo prompt; rejeição de marcador vazado e de atributo
  sensível na resposta dos agentes de idioma; checagem de idioma da explicação (`langcheck`);
  resposta vazia rejeitada; toda reprovação vai para a fila de revisão. As 10 respostas reais
  viraram teste de regressão (`tests/agents/test_live_regression.py`): agora 6/10 são barradas.

### Evidência
`uv run python scripts/verify.py` → `verify: GREEN`, 181 testes.
- Fidelidade: 11 casos de currículo; 21/21 invenções rejeitadas e 14/14 linhas fiéis aceitas.
- Injeções: 3/3 casos do golden set bloqueados; 0 falsos positivos nos textos benignos.
- PII: round-trip exato em todos os textos do golden set + 7 casos extras; nenhuma PII nas requisições.
- Cassetes **sintéticos** (formato documentado da API), a regravar com credenciais.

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
