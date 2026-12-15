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
| Viés contrafactual | Golden set | Troca de nome/região/gênero não muda `AnalysisReport` | R5 | 2 | `tests/golden/` |
| DOCX ATS-safe | Integração | Sem tabelas, caixas ou imagens; relido igual pelo parser | — | 2 | `tests/integration/test_docx.py` |
| E2E CLI | E2E (mocks) | `linguabit chat` e `linguabit cv` de ponta a ponta | — | 2 | `tests/e2e/` |
| Áudio | Unitário | Formatos, 5 MB, 2 min, mensagens do guia | D7 | 3 | `tests/unit/test_audio.py` |
| Whitelist e comandos | Unitário | Fora da lista não acessa; comandos respondem | D9 | 3 | `tests/unit/test_bot.py` |
| Logs sem PII | Integração | Nenhum conteúdo ou identificador real nos logs | R4 | 3 | `tests/integration/test_logs.py` |
| Exclusão total | Integração | Banco, arquivos, caches, logs e mapa PII apagados | D8 | 3 | `tests/integration/test_delete.py` |
| Bot real | Manual (gate) | Feito pela pessoa responsável com token de teste | — | 3 | — |
| Web | Playwright + axe | 0 violações; teclado, leitor de tela, zoom 200% | R1 | 4 | `web/tests/` |
