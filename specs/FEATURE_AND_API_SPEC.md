# Especificação de funcionalidades e APIs internas

Escopo do MVP (Fases 0–3). Interfaces em Python; nomes em inglês, textos ao usuário em pt-BR.

## 1. Componentes

### 1.1 `LLMClient` (Fase 1)
```python
class LLMClient(Protocol):
    def estimate(self, request: LLMRequest) -> CostEstimate: ...
    def complete(self, request: LLMRequest) -> LLMResponse: ...
```
- `LLMRequest`: `system_prefix` (persona, D6), `system`, `messages`, `model`, `max_tokens`, `task`.
- `CostEstimate`: `input_tokens`, `output_tokens_max`, `usd`, `model`, `provider`. Mostrado a quem
  administra e na CLI antes de cada chamada (R7, ADR-0002).
- Provedores: `AnthropicClient` (padrão `claude-haiku-5-5`, secundário `claude-sonnet-5-5`) e
  `OllamaClient` (alternativa sem crédito).
- Política de falha: 3 tentativas com backoff exponencial (1 s, 2 s, 4 s), depois o modelo secundário,
  depois a fila de revisão de quem educa. Nunca falhar em silêncio.
- Todo texto externo chega ao cliente já passado por `injection_sanitizer` e `pii_scrubber`, dentro de
  `<texto_externo>…</texto_externo>` (R6).

### 1.2 Agentes de idioma (Fase 1)
Cada agente tem `prompt.md`, `models.py` (entrada e saída Pydantic), `ALLOWED_TOOLS` (vazio para todos no
MVP) e `FAILURE_POLICY`.

| Agente | Entrada | Saída | Regras |
|---|---|---|---|
| `welcome` (acolhimento) | mensagem, idioma materno, sinais de emoção | resposta acolhedora, `next_step` | Sem correção gramatical |
| `correction` | mensagem do estudante | `acknowledgement`, `corrections[≤2]`, `explanation_native`, `next_step` | No máximo 2 erros; explicação na língua materna (R1, R9) |
| `conversation` | histórico curto, tema | resposta, pergunta de continuação | Nível ajustado ao estudante |
| `neurolearning` | erros recorrentes (agregados) | exercício curto, revisão espaçada | O registro de erros nunca é mostrado bruto ao estudante |

### 1.3 Roteador (Fase 2)
Código, não LLM-supervisor (D3). Detecta língua materna (heurística + classificador leve) e intenção:
`practice`, `question`, `vent` (desabafo), `exercise`, `cv`, `delete_data`. Sinal de frustração encaminha
para `welcome` antes de qualquer correção.

### 1.4 Pipeline de currículo (Fases 1–2)
`parser` (PDF/DOCX/TXT → `ResumeJSON`) → `pii_scrubber` → `EvidenceMap` → `recruiter_analyst`
(`AnalysisReport`) → `resume_writer` → `fidelity_validator` → `scorecard` → `pii_roundtrip` (restaura os
dados da pessoa) → saída DOCX/TXT ATS-safe (coluna única, sem tabelas, caixas ou imagens).
- `EvidenceMap`: cada linha do currículo gerado aponta para um ou mais `evidence_id` do relato original.
- `fidelity_validator`: rejeita linha sem evidência, número sem fonte, cargo inflado ou reenquadramento
  fora dos `limites` do catálogo (R2).
- `scorecard`: compara currículo e vaga colada; nunca usa atributo sensível (R5).

### 1.5 CLI (Fase 2)
- `linguabit chat`: conversa com os agentes de idioma.
- `linguabit cv --input <arquivo> [--job <arquivo>] [--lang pt-BR|en]`: roda o pipeline.
- `linguabit cv --interview`: Entrevista Guiada mínima (perfil J1).
- `linguabit admin invite`, `linguabit admin costs`: whitelist e custos.

### 1.6 Bot do Telegram (Fase 3)
Long polling (`getUpdates`, `timeout=30`). Comandos: `/start` (consentimento + confirmação de maioridade),
`/ajuda`, `/apagar_meus_dados`. Áudio OGG/MP3/WAV até 5 MB e 2 minutos, transcrito com `faster-whisper`.

Implementado em `src/linguabit/bot/`:
- **Acesso (D9):** `linguabit admin invite` gera um código de uso único (7 dias). A pessoa manda
  `/start CÓDIGO`. A whitelist guarda só o pseudônimo; o `chat_id` nunca vai para o disco.
- **Entrada:** maioridade → consentimento (texto em `bot/messages.py`, cita Anthropic e Gemini
  gratuito) → língua materna. Sem consentimento, nenhum LLM é chamado.
- **Conversa:** roteador da Fase 2 → agentes de idioma. Currículo responde que ainda é feito com a
  equipe. Só conversas privadas; grupos são ignorados. Texto puro, sem `parse_mode`.
- **Áudio:** valida tipo declarado, assinatura do arquivo, tamanho e duração; transcreve localmente
  (`uv sync --extra audio`, modelo `WHISPER_MODEL`, língua `pt`); apaga o arquivo no `finally`.
  Confiança abaixo de 0,6 → devolve o que entendeu como pergunta, sem corrigir.
- **Falhas:** "estou tentando de novo" na primeira nova tentativa; depois a mensagem de falha e a fila
  de revisão. Erro inesperado num update não derruba o laço.
- **Custos (R7):** cada estimativa aparece no console de quem administra e vai para `costs.jsonl`
  com o pseudônimo; `linguabit admin costs` resume.

## 2. Normalização de números e datas
O texto de entrada vem de pessoas com convenções diferentes (Venezuela, Haiti, Síria, Brasil). Regras:

### 2.1 Números
| Entrada | Interpretação | Regra |
|---|---|---|
| `1.500` | mil e quinhentos | Ponto seguido de exatamente 3 dígitos = separador de milhar (padrão pt-BR) |
| `1,5` | um e meio | Vírgula = decimal (pt-BR) |
| `1,500` | **ambíguo** (1,5 ou 1500) | Não interpretar. Perguntar à pessoa; até lá, manter o texto original |
| `1.5` | **ambíguo** (1,5 em notação inglesa) | Idem |
| `R$ 1.500,00` | 1500.00 BRL | Moeda explícita resolve |
| `Bs. 300` | 300 bolívares | Moeda estrangeira nunca é convertida para real |
| `uns 20`, `mais ou menos 20` | aproximado | Manter "cerca de 20"; nunca arredondar para cima |
| `٣٠٠` (algarismos arábico-índicos) | 300 | Converter algarismos; marcar `normalized=True` |

### 2.2 Datas
| Entrada | Interpretação | Regra |
|---|---|---|
| `03/04/2021` | 3 de abril de 2021 | Padrão dia/mês/ano (pt-BR, espanhol, francês) |
| `13/04/2021` | 13 de abril | Dia > 12 confirma o formato |
| `04/13/2021` | **ambíguo** (formato EUA) | Perguntar |
| `2019-2021`, `de 2019 a 2021` | período | Manter só anos se a pessoa só deu anos |
| `há 5 anos` | relativo | Converter para ano aproximado só com a data de referência registrada |
| `atualmente`, `até hoje` | período aberto | `fim = null`, exibir "atual" |

### 2.3 Princípios
- Nunca inventar precisão: se a pessoa disse "2019", o currículo não diz "março de 2019".
- Ambiguidade vira pergunta, não suposição.
- Cada valor normalizado guarda o texto original (`raw`) e o `evidence_id`.

## 3. Modelos de dados principais (rascunho)
- `ResumeJSON`: `personal` (marcadores após scrub), `objective`, `experiences[]`, `education[]`,
  `languages[]`, `skills[]`, cada item com `evidence_ids[]`.
- `AnalysisReport`: `strengths[]`, `gaps[]`, `suggested_reframes[]` (ids do catálogo), `questions[]`.
- `Scorecard`: `match_items[]` (requisito, evidência, status), `next_step`.
