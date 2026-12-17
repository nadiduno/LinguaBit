# Matriz de testes

Nenhum teste chama a API real: unitários usam mocks; contrato e golden set usam cassetes gravados.

| Área | Tipo | O que garante | Regra | Fase | Arquivo |
|---|---|---|---|---|---|
| Golden set (esquema) | Unitário | ≥ 22 casos válidos, ≥ 6 de idioma, categorias obrigatórias | — | 0 | `tests/golden/test_golden_set.py` |
| Catálogo de reenquadramentos | Unitário | ≥ 30 pares, campos obrigatórios, ids únicos | R2 | 0 | `tests/test_reenquadramentos.py` |
| AGENTS.md | Unitário | ≤ 60 linhas e R1–R9 presentes | R8 | 0 | `tests/test_repo_rules.py` |
| PII scan do repositório | Script | Nenhuma PII real em arquivos versionados | R4 | 0 | `scripts/pii_scan.py` |
| Secret scan | Script | Nenhum segredo versionado | D11 | 0 | `detect-secrets` |
| `LLMClient` | Contrato (cassete) | Formato das requisições, IDs de modelo aceitos | D1 | 1 | `tests/contract/` |
| Estimativa de custo | Unitário | Tokens × preço corretos, faixa > 100k do Haiku | R7 | 1 | `tests/unit/test_cost.py` |
| Fallback Ollama | Unitário | Sem crédito, `auto` usa Ollama | R7 | 1 | `tests/unit/test_provider_fallback.py` |
| `pii_scrubber` / round-trip | Unitário + propriedade | `restore(scrub(x)) == x`, nada de PII no prompt | R4 | 1 | `tests/unit/test_pii.py` |
| `injection_sanitizer` | Golden set | Todos os casos de injeção bloqueados | R6 | 1 | `tests/golden/` |
| `fidelity_validator` | Golden set | 0 invenções; 100% de fidelidade | R2 | 1 | `tests/golden/` |
| Agente de correção | Golden set | ≤ 2 correções, explicação na língua materna, tom R9 | R1, R9 | 1 | `tests/golden/` |
| Normalização de números e datas | Unitário | Tabela da spec §2; ambíguos viram pergunta | R2 | 1 | `tests/unit/test_normalize.py` |
| Roteador | Unitário | Frustração → acolhimento antes da correção | R9 | 2 | `tests/unit/test_router.py` |
| Viés contrafactual | Golden set | Troca de nome/região/gênero não muda `AnalysisReport` | R5 | 2 | `tests/career/test_bias_counterfactual.py` |
| DOCX ATS-safe | Integração | Sem tabelas, caixas ou imagens; relido igual pelo parser | — | 2 | `tests/career/test_document.py` |
| E2E CLI | E2E (mocks) | `linguabit chat` e `linguabit cv` de ponta a ponta | — | 2 | `tests/e2e/test_cli.py` |
| Respostas reais gravadas | Regressão (cassete) | Veredito da revisão humana de qwen3:4b e Gemini se mantém | R1, R5, R9 | 1–3 | `tests/agents/test_live_regression.py` |
| Áudio | Unitário + golden | Formatos, assinatura, 5 MB, 2 min, baixa confiança vira pergunta, áudio apagado | D7, D8 | 3 | `tests/bot/test_audio.py` |
| Convite, consentimento e comandos | Integração | Fora da lista não acessa; convite de uso único; sem LLM antes do consentimento | D9, R4 | 3 | `tests/bot/test_bot.py` |
| Logs sem PII | Integração | Nenhum texto, nome, contato ou `chat_id` em nenhum arquivo de `data/` | R4 | 3 | `tests/bot/test_bot.py` |
| Exclusão total | Integração | Lista de acesso, erros, logs, custos, áudio, caches e mapa PII; outras pessoas intactas | D8 | 3 | `tests/bot/test_erasure.py` |
| Telegram e polling | Unitário (mock HTTP) | Token nunca aparece em erro; offset salvo; falha nunca derruba nem silencia | D3, D11 | 3 | `tests/bot/test_telegram_and_polling.py` |
| CLI de administração | E2E | `admin invite`, `admin costs`, `bot` sem token ou chave | D9, R7 | 3 | `tests/e2e/test_admin_cli.py` |
| Bot real | Manual (gate) | Feito pela pessoa responsável com token de teste | — | 3 | `docs/PROGRESS.md` (roteiro) |
| Web | Playwright + axe | 0 violações; teclado, leitor de tela, zoom 200% | R1 | 4 | `web/tests/` |
| Web demo | pytest + Playwright | só casos sintéticos; código de acesso; resultado assinado recusa edição; limite diário | R2, R4, R7 | 5 | `tests/web/test_demo.py`, `web/tests/demo.spec.ts` |
