# ADR-0002: Provedores e modelos de LLM

- **Status:** aceita
- **Data:** 2026-12-15
- **Altera:** a redação de R7 e as decisões D1 e D2 do `docs/PROMPT-MESTRE.md` (ver R8)

## Contexto
O plano original previa Haiku para acolhimento e Sonnet para correção e currículo, com Ollama como
provedor de primeira classe. A pessoa responsável pediu o menor custo possível com modelos da Anthropic
e decidiu manter o Ollama só como alternativa quando não houver crédito (opção "a", 2026-12-15).

Preços consultados em platform.claude.com/docs/en/about-claude/pricing em 2026-12-15 (USD por milhão de tokens):

| Modelo | Entrada | Saída | Leitura de cache |
|---|---|---|---|
| Claude Haiku 5.5 (prompt ≤ 100 mil tokens) | 0,10 | 0,50 | 0,01 |
| Claude Haiku 5.5 (prompt > 100 mil tokens) | 0,50 | 2,50 | 0,05 |
| Claude Sonnet 5.5 | 2 | 10 | 0,10 |
| Claude Opus 5.5 | 4 | 20 | 0,20 |

## Decisão
- **Interface única `LLMClient`** com dois provedores: `AnthropicClient` e `OllamaClient`.
- **Padrão:** `claude-haiku-5-5` para todas as tarefas (acolhimento, conversa, correção, currículo, validação).
- **Secundário:** `claude-sonnet-5-5`, usado só (1) após 3 falhas do Haiku com backoff e (2) numa etapa
  do currículo em que o Haiku não atinja 100% de fidelidade no golden set. Cada promoção exige um ADR.
- **Opus e Fable:** só por pedido explícito.
- **Ollama:** alternativa local quando não houver crédito ou internet (`LLM_PROVIDER=auto`). Modelo
  inicial `qwen3:8b`, configurável por `OLLAMA_MODEL`. Deve passar no mesmo golden set (com tolerância de
  qualidade documentada na Fase 1), mas não precisa ser o caminho principal.
- **Prompts mantidos abaixo de 100 mil tokens** para não cair na faixa mais cara do Haiku 5.5.
- **Cache de prompt** para a persona (D6) e o catálogo de reenquadramentos.
- **Estimativa de custo** antes de cada chamada, exibida a quem administra e na CLI, nunca ao estudante
  a cada mensagem (pode gerar ansiedade e contraria R9). O custo por pessoa fica registrado sem PII.
- **DeepSeek** fora do MVP.

## Nova redação de R7
> Custo é acessibilidade: estimativa de custo (tokens × preço) antes de cada execução que chame LLM,
> exibida a quem administra e na CLI. Claude Haiku 5.5 é o padrão; Ollama é a alternativa local quando
> não houver crédito, e precisa continuar funcionando.

## Consequências
- Custo estimado por currículo: cerca de US$ 0,01 com Haiku (contra cerca de US$ 0,17 no plano anterior).
- Os modelos Claude 4.7 em diante geram cerca de 30% mais tokens para o mesmo texto: estimar com o
  endpoint de contagem de tokens, não por número de caracteres.
- Os IDs `claude-haiku-5-5` e `claude-sonnet-5-5` vêm do ambiente atual; um teste de contrato (com
  cassete) na Fase 1 confirma que a API os aceita.
- Risco de qualidade do Haiku em explicações em crioulo haitiano e árabe: medir na Fase 1.
