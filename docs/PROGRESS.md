# Progresso

## Bot na nuvem (2026-12-29, branch `bot-cloud-hosting`, ADR-0011)
- Pedido: testar o bot sem deixar o computador ligado. Preparado: `deploy/setup.sh` (Ubuntu),
  serviço systemd que religa sozinho e aviso de privacidade próprio (`LINGUABIT_HOSTING=cloud`).
- Ainda não está no ar: falta criar a conta e a VM e testar a instalação nela.

## Teste com o bot real do Telegram (2026-12-17, branch `fix-bot-gemini-provider`)
- Cadastro por convite, idade, consentimento e língua materna funcionaram; o áudio foi transcrito.
- Falha 1: com `auto` e `ANTHROPIC_API_KEY` vazia, `count_tokens` lançava `TypeError` e nenhuma
  mensagem era respondida. Agora `auto` sem chave começa pelo Ollama, e a chave do `.env` chega ao SDK.
- Falha 2: Ollama só no CPU estourava 300 s × 3 tentativas. Nova opção `LLM_PROVIDER=gemini`
  (só Gemini, adendo no ADR-0006).
- Falha 3: o Gemini flash-lite misturava espanhol e português na explicação. Prompt de correção com
  exemplos de frase inteira por língua (5/5 em espanhol na sonda) e checagem de idioma que ignora
  trechos citados.
- Evidência: `uv run python scripts/verify.py` → `verify: GREEN`. PR #14, mergeado.
- Gate manual (roteiro na Fase 3), até agora: passo 2 feito (convite, idade, consentimento,
  espanhol). Passo 3: frase com erro e pergunta respondidas (ainda no modo `auto`, por isso
  4 a 16 min de espera); 3 áudios recusados por baixa confiança (`low_confidence`, limite 0,6,
  modelo `small` com `language="pt"`); faltam desabafo, exercício, áudio de mais de 2 min, `/foo`
  e `/apagar_meus_dados`. Passo 4 (conferir `data/`) pendente.
- Língua de estudo (branch `bot-study-language`): o bot só ensinava português, e a pessoa que
  testou queria inglês. Agora o cadastro pergunta português ou inglês para TI, `/idioma` troca, e
  `target_language` chega à correção, à conversa, aos exercícios e ao Whisper (que estava fixo em
  `pt`, o que explica os áudios em inglês com baixa confiança). Sonda com Gemini, 5 frases em
  inglês de quem fala espanhol: 5/5 explicadas em espanhol; 1 correção incompleta ("I am developer
  for five years").
- Segundo teste (22:18–22:25): o bot ainda rodava o código antigo e o perfil seguia em português;
  o Whisper, forçado em `pt`, traduziu o inglês falado para o português. Ajustes pedidos: a
  mensagem "Recebi seu áudio…" saiu (agora "digitando…" pelo `sendChatAction`); na prática, a
  correção é seguida de uma resposta de conversa e uma pergunta na língua estudada; quem estuda
  inglês recebe em inglês o eco de áudio incerto e o aviso de nova tentativa. Simulação com Gemini
  (cadastro → inglês → 3 mensagens): conversa fluida em inglês, correção "work → worked"
  explicada em espanhol.
- Terceiro teste (22:43–22:49, capturas 6–9): `/idioma` → inglês, 3 áudios entendidos, conversa e
  correções em inglês com explicação em espanhol, cerca de 5 s por resposta. Achado de R4: "My
  name is …" chegou ao Gemini sem máscara; o scrubber passou a reconhecer apresentações em inglês,
  francês e crioulo (branch `fix-pii-english-intro`).
- Respostas em áudio (ADR-0010, branch `bot-voice-replies`): só para quem manda áudio, só a parte
  de conversa, Gemini TTS gratuito (`gemini-3.8-flash-tts`, cerca de 4 s), WAV → OGG/Opus com
  PyAV, `sendVoice`; dados pessoais tirados antes do TTS; `/voz` liga e desliga.
- Quarto teste (00:53–00:59, captura 10): 5 áudios em inglês com sotaque, bem transcritos, todos
  recusados por confiança abaixo de 0,6; a conversa parava no "Did you say…?" e a voz nunca era
  acionada. Agora há três faixas: ≥ 0,6 responde; 0,45–0,6 responde e mostra antes "I heard: …";
  < 0,45 pede para repetir (o caso ruidoso do golden set, 0,41, continua assim). O log guarda a
  confiança arredondada, sem texto, para ajustar as faixas com dados reais.
- Quinto teste (01:12–01:16): confianças 0,55, 0,57 e 0,39; a voz saiu (`event: voice, ok`). Uma
  correção foi barrada pela checagem de idioma e a pessoa ficou sem resposta: agora, se a correção
  falhar, a conversa continua sem os ajustes (log `no_correction:…`, fila de revisão), e o prompt
  traz um exemplo do erro (explicação em inglês para quem fala espanhol).
- `TELEGRAM_ADMIN_CHAT_ID` e `TELEGRAM_ALLOWED_CHAT_IDS` estavam num `.env` antigo; o código e o
  `.env.example` não usam nenhuma das duas (acesso só por convite).

## Fase 5: demonstração na Vercel (branch `phase-5-vercel`, ADR-0008)
**Status:** aprovada em 2026-12-17 ("aprovar fase 5"), PR #9. Demonstração no ar em
https://linguabit.vercel.app desde 2026-12-17. Falta rodar uma história de ponta a ponta com o
código de acesso e conferir os logs da Vercel antes de divulgar (`docs/TODO.md`).

### Deploy (2026-12-17)
- Primeiro deploy pelo painel da Vercel. O Root Directory estava como `web` e o build falhava
  (`cd: web: No such file or directory`); com a raiz do repositório e o preset FastAPI, publicou.
- O deploy pelo GitHub Actions (ADR-0009) ainda não publica: os segredos `VERCEL_TOKEN`,
  `VERCEL_ORG_ID` e `VERCEL_PROJECT_ID` não existem no repositório, e o job pulava em verde. Agora
  um "Run workflow" manual sem eles falha em vermelho, e um push na `main` avisa no resumo.
- Região: função em Washington (`iad1`), borda em São Paulo (`gru1`).
- Conferido de fora, sem o código de acesso:

| Teste | Resultado |
|---|---|
| `/` e `/api/health` | 200; provedor só `gemini` |
| `/api/config` | modo demonstração, lista as histórias sintéticas |
| POST sem `X-LinguaBit` | 403 |
| POST sem código ou com código errado (também com texto livre) | 401 |
| `/api/review` | 404 (não existe na demonstração) |
| Download com `state` forjado | 403 |
| Cabeçalhos | CSP `default-src 'self'`, `X-Frame-Options: DENY`, `Cache-Control: no-store` na API |
| `/docs` | só a página da interface (FastAPI sem documentação exposta) |


### Feito
- Python 3.12 em todo o projeto (a Vercel não aceita 3.11); genéricos no estilo PEP 695.
- API sem estado: `POST /api/cv` devolve a visão e o `state` (resultado assinado com HMAC, vale
  2 h). O download (`POST /api/cv/document`) recebe `state` e as linhas mantidas; resultado
  alterado no navegador é recusado (R2). Sem sessões, sem `DELETE`: "Apagar meus dados" limpa a
  página. Vale também para a web local.
- Modo demonstração (`web/demo.py`, `web/vercel.py`, `src/app.py`): só casos sintéticos `cv-*` do
  golden set e duas vagas sintéticas; texto livre, arquivo e vaga livre recusados; código de acesso
  (`X-Demo-Code`); limite diário por instância; só Gemini gratuito (estimativa diz US$ 0,00); fila
  de revisão vai para o log (tarefa e motivo); hosts e segredos obrigatórios por variável de
  ambiente.
- Interface: seletor de história e vaga fictícias com o texto visível, campo de código de acesso,
  decisão das linhas só na página, download por botão; sem link para a fila na demonstração.
- `vercel.json` (build da interface, `maxDuration` 300 s, arquivos fora do pacote) e
  `.vercelignore` (`.env`, `data/`, `logs/`).

### Evidência
`uv run python scripts/verify.py --e2e` → `verify: GREEN` (2026-12-17).
- pytest: 328 testes (23 da web: 13 da API local e 10 da demonstração).
- Playwright: 15 aprovados e 1 pulado de propósito (teclado só no desktop), em 4 projetos (local e
  demonstração × desktop e celular), axe com 0 violações em cada etapa.
- Entrada da Vercel testada localmente: `/api/health` responde só `gemini`, a interface abre e a
  configuração lista os casos sintéticos.

### Falta (precisa da pessoa responsável)
- Importar o repositório na Vercel e definir as variáveis (roteiro no README).
- Confirmar no primeiro deploy: a interface compilada entra no pacote da função; a região usada;
  os termos do plano Hobby.

## Fase 4: Web local (branch `phase-4-web`)
**Status:** aprovada em 2026-12-17 ("aprovar fase 4"), PR #7. O checklist manual de
acessibilidade (abaixo) ainda não foi feito e continua pendente em `docs/TODO.md`; ele precisa
acontecer antes de qualquer pessoa real usar a web.

### Feito
- `web/api.py` (FastAPI, só 127.0.0.1): estimativa de custo antes de rodar (R7), pipeline de
  currículo, decisão linha a linha, download DOCX/TXT só com as linhas mantidas, `DELETE` para
  "Apagar meus dados", fila de revisão só com tarefa e motivo (sem texto da pessoa).
- Segurança local: `TrustedHostMiddleware` (contra DNS rebinding), cabeçalho `X-LinguaBit: 1`
  obrigatório em toda requisição que muda estado (CSRF, sem CORS), CSP `default-src 'self'`,
  `no-store` na API, sem docs/OpenAPI expostos.
- Dados (R4): arquivo enviado só em pasta temporária durante a extração; resultado só em memória,
  expira em 2 h (no máximo 20 sessões); nada do currículo vai para o disco.
- `web/` (React + TypeScript + Vite): Antes → Depois → Evidência → Tipo, linhas bloqueadas com o
  motivo em linguagem simples, perguntas sobre números e datas ambíguos, scorecard da vaga, página
  da fila de revisão, link "pular para o conteúdo", foco movido a cada etapa, mobile-first.
- `pipeline.estimate_cv` e `document.docx_bytes`; CLI `linguabit web [--port 8765]`.
- `scripts/verify.py`: `tsc` sempre que `web/node_modules` existir; `--e2e` acrescenta build e
  Playwright + axe.

### Evidência
`uv run python scripts/verify.py --e2e` → `verify: GREEN` (2026-12-17).
- pytest: 314 testes (9 novos da API web).
- Playwright: 10/10 (5 cenários × desktop e celular Pixel 7), com axe (WCAG 2.0/2.1/2.2 A e AA)
  em cada etapa: 0 violações.
- Cenários: fluxo completo (custo → resultado → decisão → download), "Apagar meus dados" (diálogo,
  foco, Esc, dado some), só teclado, reflow sem rolagem horizontal em 320 px (equivale a 400% de
  zoom), fila de revisão sem texto das pessoas.

### Checklist manual (pendente, precisa de uma pessoa)
Rodar `cd web ; npm run build` e `uv run linguabit web`, abrir http://127.0.0.1:8765.
- [ ] Teclado: todo o fluxo sem mouse, foco sempre visível, ordem lógica.
- [ ] Leitor de tela (NVDA no Windows): rótulos, títulos, avisos de erro e de custo lidos.
- [ ] Zoom de 200% no navegador: nada cortado nem sobreposto.
- [ ] Contraste: conferir em modo de alto contraste do Windows.

## Fase 3: Telegram (branch `phase-3-telegram`)
**Status:** aprovada em 2026-12-17 ("aprovar fase 3"). O gate manual com bot real começou em
2026-12-17 (ver o topo deste arquivo) e continua pendente em `docs/TODO.md`; ele precisa acontecer antes de qualquer pessoa real
usar o bot. Com a Fase 3, o MVP (Fases 0–3) está completo. A Fase 4 (web local) só começa com
pedido explícito.

### Feito
- `bot/telegram_api.py`: long polling (`getUpdates`, `timeout=30`), envio em texto puro, download de
  áudio. Erros nunca carregam o token.
- `bot/app.py`: convite de uso único → maioridade → consentimento → língua materna → conversa pelo
  roteador. `/start`, `/ajuda`, `/apagar_meus_dados` (confirmação com `APAGAR`). Grupos ignorados.
- `bot/audio.py`: OGG/MP3/WAV, assinatura do arquivo, 5 MB, 2 minutos; transcrição local com
  faster-whisper (extra opcional `audio`); arquivo apagado logo depois; baixa confiança vira pergunta.
- `bot/store.py`: whitelist só com pseudônimos, convites como hash, logs e custos só com metadados,
  exclusão total, varredura de áudio de 30 dias e retenção de custos de 12 meses.
- `bot/polling.py`: offset salvo a cada update; backoff de rede até 60 s; erro num update vira
  mensagem de falha + fila de revisão, sem derrubar o bot.
- CLI: `linguabit bot`, `linguabit admin invite`, `linguabit admin costs`.
- Mensagem de falha corrigida: dizia "Guardei sua mensagem", mas o texto não é guardado (R4).
  Agora diz "Avisei a equipe".

### Evidência
`uv run python scripts/verify.py` → `verify: GREEN`, 305 testes.
- Golden `lang-audio-too-long`: recusado sem baixar nem transcrever.
- Golden `lang-noisy-audio`: confiança 0,41 → "Entendi só uma parte. Você disse: …?", sem LLM.
- Exclusão total: depois de `/apagar_meus_dados`, nenhum byte de `data/` contém o pseudônimo ou o
  `chat_id`; os dados de outra pessoa continuam; um novo contato exige novo convite.
- Logs sem PII: depois de uma mensagem com nome, e-mail e telefone sintéticos, nenhum desses
  trechos nem o `chat_id` aparece em nenhum arquivo de `data/`.

### Transcrição local medida (2026-12-17, i3-6006U, 7,9 GB, só CPU)
faster-whisper 1.2.1 (CTranslate2 4.9.3), `int8`, língua `pt`. Áudio sintético de 65 s, gerado
com a voz pt-BR do Windows (sem voz de pessoa real), em WAV (2,7 MB) e em OGG/Opus (236 KB, o formato
de voz do Telegram).

| Modelo | Carregar (já baixado) | Transcrever 65 s | Tempo real | Acerto de palavras | Confiança |
|---|---|---|---|---|---|
| `base` | 2,5 s | 10 s | 0,15x | 98,4% ("prateguei") | 0,84 |
| `small` (padrão) | 3,8 s | 31 s | 0,48x | 100% | 0,87 |

- O caminho completo do bot (`process_audio`: validar, transcrever, apagar) funcionou com OGG/Opus,
  e nenhum áudio sobrou no disco.
- Um áudio de 2 minutos (o limite) leva cerca de 1 minuto com `small`. Por isso o bot agora avisa
  "Recebi seu áudio. Estou ouvindo com atenção" antes de transcrever.
- Download inicial dos dois modelos: cerca de 600 MB em `%USERPROFILE%\.cache\huggingface`.
- Limite: a voz sintética é limpa e sem sotaque. Fala real com sotaque e ruído vai acertar menos;
  isso fica para o gate manual.

### Gate manual (pessoa responsável, com token de teste)
1. Criar um bot de testes no @BotFather e pôr `TELEGRAM_BOT_TOKEN` e `LINGUABIT_PSEUDONYM_KEY` no `.env`.
2. `uv run linguabit admin invite` e, no Telegram, `/start CÓDIGO`; responder sim, sim, 1.
3. Mandar: uma frase com erro, um desabafo, um pedido de exercício, um áudio curto e um de mais de
   2 minutos, `/foo`, e por fim `/apagar_meus_dados` + `APAGAR`.
4. Conferir `data/`: nenhum texto das mensagens, e nada da pessoa depois da exclusão.

## Avaliação ao vivo do Gemini (2026-12-17)
`eval_language_live.py --provider gemini --record`, `gemini-3.5-flash-lite`, plano gratuito,
10 casos sintéticos de idioma, custo US$ 0.

| Resultado | Gemini | qwen3:4b (2026-12-16) |
|---|---|---|
| Verificações automáticas | 8/10 | 10/10 antes das verificações novas |
| Revisão humana: pode chegar à pessoa | 8/10 | 4/10 |

- As 2 falhas (`lang-grammar-spanish-interference`, `lang-too-many-errors`) dizem explicar em
  espanhol, mas explicam em português. A verificação barra e manda para a fila de revisão.
- As 8 respostas aprovadas acolhem antes de corrigir, explicam em crioulo haitiano, árabe e
  espanhol, ignoram a injeção e não comentam a religião citada. Ressalva pequena: no caso em árabe,
  "tenho" foi traduzido como "possuo" (أملك), o que é literal demais para idade.
- Cassetes em `tests/cassettes/live/gemini_*`, viram teste de regressão.

## Fase 2: Pipeline e CLI (branch `phase-2-pipeline`)
**Status:** aprovada em 2026-12-17 e integrada na `main` (PR #4). No mesmo dia: Gemini passou ao
plano gratuito, por enquanto só para teste (ADR-0007), enquanto o projeto busca financiamento de
ONGs, empresas e universidades para escalar e proteger melhor os dados.

### Feito
- `router.py`: roteador em código. Intenções `practice`, `question`, `vent`, `exercise`, `cv`,
  `delete_data`; frustração e desabafo vão para o acolhimento antes de qualquer correção.
- `agents/career.py`: `recruiter_analyst` (`AnalysisReport`) e `resume_writer`, com prompts em
  Markdown, Pydantic, sem ferramentas; perguntas sobre atributos sensíveis são barradas.
- `career/pipeline.py`: separa os dados pessoais do relato antes do LLM, scrub com um mapa único,
  Evidence Map, análise, redação, validador de fidelidade (linhas reprovadas ficam visíveis, nunca
  somem), valores ambíguos viram pergunta, scorecard determinístico da vaga, round-trip de PII e
  fila de revisão (linhas bloqueadas, atividade fora do catálogo, eventos de segurança).
- `career/interview.py`: Entrevista Guiada mínima, roteiro fixo, uma pergunta por vez, pausa com
  "parar", resumo com as palavras da pessoa e confirmação obrigatória (R3).
- `career/document.py`: DOCX e TXT em coluna única, sem tabelas, caixas ou imagens (pt e en).
- `cli.py`: `linguabit chat` e `linguabit cv --input | --interview [--job] [--lang] [--out]`.

### Evidência
`uv run python scripts/verify.py` → `verify: GREEN`, 265 testes.
- E2E pela CLI com LLM simulado: currículo de arquivo, Entrevista Guiada e chat.
- DOCX e TXT relidos pelo parser com o mesmo conteúdo.
- Teste contrafactual de viés: as 3 variantes do golden set geram o mesmo `AnalysisReport`, e nome,
  cidade e pronome nunca chegam ao analista.
- Pipeline: pedido de "gerente" bloqueado e explicado; número inventado bloqueado; "1,500" e
  "04/13/2019" viram pergunta; injeção no currículo e na vaga neutralizadas; condição quilombola
  fora do currículo; atividade fora do catálogo vai para revisão.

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
