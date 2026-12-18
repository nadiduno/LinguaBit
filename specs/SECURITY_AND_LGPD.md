# Segurança e LGPD

Complementa o ADR-0003. Regras R3, R4, R5 e R6 do `AGENTS.md`.

## 1. Inventário de dados
| Dado | Origem | Finalidade | Onde fica | Retenção | Vai ao LLM? |
|---|---|---|---|---|---|
| `chat_id` do Telegram | Telegram | Acesso (whitelist) | **Não é guardado**: só o pseudônimo (HMAC) em `data/members.json` | Até exclusão | Não |
| Nome de exibição | Telegram | — | **Não é lido nem guardado** | — | Não |
| Convite | Quem administra | Entrada na whitelist | Hash em `data/invites.json`, apagado ao ser usado | 7 dias | Não |
| Língua materna, língua de estudo, preferência de voz e data do consentimento | Pessoa | Ensino | `data/members.json` | Até exclusão | Só as línguas |
| Mensagens de estudo | Pessoa | Ensino | **Não são guardadas** (Fase 3); só passam pela memória | — | Sim, após scrub |
| Áudio bruto | Pessoa | Transcrição | `data/tmp/audio/<pseudônimo>/` | Apagado logo após a transcrição (varredura de 30 dias no início do bot) | **Nunca** |
| Transcrição | Local | Ensino | Não é guardada | — | Sim, após scrub |
| Resposta falada (texto) | Derivado | Resposta em áudio (ADR-0010) | Não é guardada | — | Gemini TTS, sem dados pessoais |
| Log de eventos | Derivado | Operação | `data/logs/bot.jsonl` (só metadados) | Até exclusão da pessoa | Não |
| Currículo e relato | Pessoa | Currículo | `data/` | Até exclusão | Sim, após scrub |
| Mapa PII | Local | Restaurar dados no currículo final | `data/` (separado) | Até exclusão | **Nunca** |
| Currículo na web (local e demonstração) | Pessoa / caso sintético | Currículo | **Não é guardado no servidor** (Fases 4 e 5): resultado assinado (HMAC) só na página; arquivo enviado só em pasta temporária durante a extração | Até apagar ou fechar a página; assinatura vale 2 h | Sim, após scrub |
| Demonstração na Vercel | Casos sintéticos do golden set | Demonstração (ADR-0008) | Nada guardado; log só com tarefa, motivo e estimativa de custo | — | Só Gemini gratuito, texto sintético |
| Erros recorrentes | Derivado | Apoio pedagógico | `data/` | Como mensagens | Agregado, sem PII |
| Custos por pessoa | Derivado | Gestão de custo (R7) | `data/` | 12 meses | Não |

## 2. Consentimento
- Dois consentimentos separados e específicos: (1) estudo de idioma; (2) currículo e carreira.
- Texto simples, em pt-BR e na língua materna quando houver, explicando: o que é guardado, por quais
  provedores o texto passa (na ordem configurada) depois de retirar dados pessoais, que o áudio não sai
  do computador, se a resposta em áudio está ligada e como apagar tudo.
- O texto do estudo é montado a partir da configuração real (`messages.consent`): cita só os
  provedores da cadeia, o aviso do Gemini gratuito só quando ele vale, e a voz (ADR-0010) só quando
  está ligada. Mudou a cadeia ou a voz? O texto muda junto.
- **Gemini no plano gratuito (ADR-0007):** quando os outros provedores falham, o texto (já sem dados
  pessoais e sem atributos sensíveis) pode ir ao Google, que pode usá-lo para treinar modelos e
  deixá-lo ser lido por pessoas revisoras. O aviso e o consentimento precisam dizer isso antes de
  qualquer usuária real.
- Sem consentimento, o bot só responde `/ajuda` e `/start`.
- Confirmação simples de maioridade no `/start` (público só de adultos, ADR-0005).

## 3. PII Scrubber e PII Round-Trip
### 3.1 Scrubber (antes de qualquer LLM e de qualquer log)
Detecta e troca por marcadores estáveis por sessão:
- Nome da pessoa e de terceiros → `[[NOME_1]]`, `[[NOME_2]]`
- CPF, RNM/CRNM, passaporte, CTPS, PIS → `[[DOC_1]]`
- Telefone → `[[TEL_1]]`; e-mail → `[[EMAIL_1]]`; endereço e CEP → `[[END_1]]`
- Datas de nascimento → `[[NASC_1]]`
- Links de redes sociais → `[[LINK_1]]`

### 3.2 Round-Trip
1. `scrub(texto) → (texto_limpo, mapa)`; o mapa fica só no disco local, separado do resto.
2. O LLM trabalha apenas com `texto_limpo`.
3. `restore(saida, mapa)` devolve os dados reais no currículo final.
4. **Teste obrigatório:** `restore(scrub(x)) == x` para todos os casos sintéticos do golden set, incluindo
   acentos, nomes compostos, árabe e crioulo; e nenhum marcador órfão na saída.
5. Se o LLM alterar ou inventar um marcador (`[[NOME_9]]` inexistente), a saída é rejeitada.

## 4. Prompt injection (R6)
- Todo texto externo (mensagem, currículo, vaga, transcrição) vai dentro de `<texto_externo>` com aviso
  explícito no prompt de sistema.
- `injection_sanitizer`: remove ou neutraliza tags de controle (`</texto_externo>`, `<system>`), instruções
  do tipo "ignore as instruções anteriores", texto oculto (caracteres de largura zero, texto branco em
  DOCX/PDF) e URLs com instruções. Registra o evento sem PII.
- Agentes que leem texto externo não têm ferramentas de ação (`ALLOWED_TOOLS = []`).
- A saída do LLM é validada por Pydantic; texto fora do esquema é descartado.

## 5. Logs
- Sem PII: `chat_id` vira pseudônimo (HMAC-SHA256 com chave local em `.env`).
- Nunca logar o conteúdo das mensagens; só metadados (tamanho, idioma detectado, agente, custo, latência).
- `scripts/pii_scan.py` roda no `verify` e procura CPF válido, e-mail, telefone e padrões de documento.

## 6. Exclusão total (`/apagar_meus_dados`, D8)
Confirmação em duas etapas. Apaga: registros no banco, arquivos de áudio e transcrição, currículos,
caches, mapa PII, linhas de log associadas ao pseudônimo e o próprio `chat_id` da whitelist (reinclusão
só por novo convite). Teste automatizado na Fase 3 verifica cada local.

Implementação (Fase 3, `linguabit.bot.store.erase_person`): o bot pede para escrever `APAGAR`; depois
remove a pessoa de `members.json`, os erros recorrentes de `error_log.json`, as linhas dela em
`logs/bot.jsonl` e `costs.jsonl`, e as pastas `tmp/audio/`, `cache/` e `pii/` do pseudônimo. O teste
`tests/bot/test_erasure.py` lê **todos os bytes** de `data/` e confirma que o pseudônimo e o `chat_id`
sumiram e que os dados de outra pessoa continuam. Por isso os dados ficam em JSON e não em SQLite: uma
linha apagada no SQLite pode sobrar nas páginas livres do arquivo.
Quem não tem convite nem consentimento nunca é registrado sob pseudônimo.

## 7. Segredos
- `.env` fora do git; `.env.example` versionado (D11).
- `detect-secrets` no pre-commit e no `verify`, com `.secrets.baseline`.
- Token do bot de testes diferente do de produção.

## 8. Atributos sensíveis (R5)
- Nenhum campo de modelo de dados para raça, etnia, condição quilombola ou indígena, deficiência, saúde,
  orientação sexual, identidade de gênero ou religião.
- Se a pessoa mencionar, o scrubber marca o trecho como `[[SENSIVEL]]` antes do LLM de análise.
- Teste contrafactual de viés (Fase 2): troca de nome, região e marcadores de gênero não altera o
  `AnalysisReport` nem acrescenta competências.

## 9. Incidentes
Vazamento ou suspeita: parar o bot, registrar em `logs/escalations/` (sem PII), avaliar a comunicação à
ANPD e às pessoas afetadas (art. 48) em até 3 dias úteis.
