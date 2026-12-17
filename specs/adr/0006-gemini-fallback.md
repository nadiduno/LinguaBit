# ADR-0006: Gemini API como última alternativa, depois do Ollama

- **Status:** aceita ("aprovar fase 1 sem anthropic e com gemini", 2026-12-16); a regra "só plano
  pago" foi substituída pelo ADR-0007 (plano gratuito, 2026-12-17)
- **Data:** 2026-12-16
- **Altera:** ADR-0002 (lista de provedores)

## Contexto
Em 2026-12-16 a pessoa responsável pediu o Gemini API como alternativa "em caso de o Ollama dar erro".
No mesmo dia, o `qwen3:8b` não carregou neste computador: 7,9 GB de RAM no total, só 0,4 GB livres
durante a carga, CPU Core i3-6006U. Assim, sem crédito na Anthropic, hoje não há resposta nenhuma.

Termos do Gemini API consultados em 2026-12-16:
- **Plano gratuito:** o Google usa o que é enviado e as respostas para melhorar produtos e modelos, e
  pessoas podem ler, anotar e processar as entradas e saídas. Os termos pedem para não enviar dados
  pessoais ou sensíveis. Isso conflita com R4 e com a LGPD, mesmo com o scrubber de PII: a mensagem
  pseudonimizada ainda é a história de vida de uma pessoa migrante ou refugiada.
- **Plano pago (faturamento ativo no projeto Google Cloud):** o Google não usa prompts nem respostas para
  melhorar produtos; guarda registros por tempo limitado só para detectar abuso.
- Modelo mais barato estável: `gemini-3.5-flash-lite`, US$ 0,30 por milhão de tokens de entrada e
  US$ 2,50 de saída (os tokens de raciocínio contam como saída).

## Decisão
- `GeminiClient` implementa `LLMClient` por REST (`generateContent` e `countTokens`, v1beta), com a chave
  no cabeçalho `x-goog-api-key`, nunca na URL (a URL aparece em logs).
- Ordem com `LLM_PROVIDER=auto`: Haiku → Sonnet → **Ollama → Gemini** → fila de revisão.
  Com `LLM_PROVIDER=ollama`: Ollama → Gemini → fila de revisão.
- Adendo 2026-12-17 (teste com o bot real): `LLM_PROVIDER=gemini` usa só o Gemini, sem Anthropic e
  sem Ollama. Motivo: sem crédito na Anthropic e com o Ollama só no CPU (qwen3:8b estourou 300 s por
  tentativa, cerca de 15 min por mensagem). Com `auto` e `ANTHROPIC_API_KEY` vazia, a cadeia começa
  pelo Ollama. `gemini-3.5-flash` levou 64 s para uma resposta curta no plano gratuito; o padrão
  continua `gemini-3.5-flash-lite` (2 s).
- **Só o plano pago.** O Gemini fica desligado até `GEMINI_PAID_TIER=true`, definido por quem administra
  depois de ativar o faturamento. Com chave mas sem essa confirmação, o sistema avisa e não usa o Gemini.
- Passa pelos mesmos controles dos outros provedores: estimativa de custo antes de cada chamada (R7),
  scrubber de PII e sanitizador de injeção, saída em JSON Schema validada por Pydantic, sem ferramentas.
- Esforço: `thinkingLevel` segue o mesmo `effort` (padrão `LOW`).

## Consequências
- Custo por currículo com Gemini: cerca de US$ 0,04 (três vezes o Haiku), aceitável só como alternativa.
- Dados passam a ir também para o Google (plano pago): atualizar `specs/SECURITY_AND_LGPD.md` e o aviso de
  privacidade antes de usuários reais.
- Cassetes do Gemini são sintéticos até a primeira execução real; pontos a confirmar ao vivo: suporte
  de `responseJsonSchema` aos esquemas do Pydantic (`$defs`, `$ref`), `thinkingLevel` no flash-lite e se
  os tokens de raciocínio contam no `maxOutputTokens`.
