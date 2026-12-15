# Pendências

## Para a pessoa responsável decidir
- [ ] Revisar os 32 pares do catálogo de reenquadramentos com alguém da área de carreira.

## Fase 1 (Núcleo)
- [ ] `LLMClient` com `AnthropicClient` (Haiku 5.5 padrão, Sonnet 5.5 secundário) e `OllamaClient` (alternativa sem crédito).
- [ ] Teste de contrato com cassete confirmando os IDs `claude-haiku-5-5` e `claude-sonnet-5-5`.
- [ ] Estimativa de custo com o endpoint de contagem de tokens (o novo tokenizador gera cerca de 30% mais tokens).
- [ ] Instalar o Ollama e baixar `qwen3:8b` para os testes de fallback.
- [ ] `pii_scrubber`, `pii_roundtrip`, `injection_sanitizer`, Evidence Map, `fidelity_validator`, `scorecard`,
      `reenquadramento_catalog` (reaproveitar `linguabit.data_files.load_reframe_catalog`).
- [ ] Parser de currículo (PDF, DOCX, TXT).
- [ ] Agentes de idioma; medir a qualidade das explicações em crioulo haitiano e árabe.

## Depois
- [ ] Rever o ADR-0003 (hospedagem) antes de abrir para mais pessoas.
- [ ] Criptografia do disco onde fica `data/` (Windows 10 Home não tem BitLocker).
