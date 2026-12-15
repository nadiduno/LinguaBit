# LINGUABIT: PROMPT MESTRE PARA CLAUDE CODE

## 0. Como trabalhar
- Você está na raiz do repositório LinguaBit (github.com/nadiduno/LinguaBit). Comece com `git status` e `git remote -v`. Se o `origin` não estiver configurado, configure-o para esse repositório. Se a pasta já tiver arquivos, liste-os e não sobrescreva nada sem perguntar.
- Comece em **Plan mode**. Não crie arquivos nem instale dependências até eu escrever `Aprovar Plano`.
- Ao fim de cada fase, pare. Mostre as evidências (comandos e saídas resumidas) e aguarde `Aprovar Fase N`.
- Se encontrar contradição, ambiguidade ou risco, liste em "Divergências e perguntas". Não resolva em silêncio.
- Textos para a pessoa usuária: português do Brasil, simples e acolhedor. Código, identificadores e mensagens de commit: inglês.
- Ambiente: Windows 11, PowerShell 7, Python 3.11, `uv`. Use `pathlib`. Commits pequenos, uma branch por fase.

## 1. Missão
Plataforma de aprendizagem de idiomas (português para não nativos, inglês para TI; mandarim fica para uma fase futura) com apoio à carreira. O público são migrantes, refugiados, comunidades ribeirinhas da Amazônia e quilombolas.

Fluxo principal: aprender o idioma → praticar entrevista → montar o currículo com a trajetória real da pessoa, em pt-BR e, quando útil, em inglês.

O estudante deve sentir-se seguro para errar. O agente acolhe antes de corrigir. A conexão humana vem antes da precisão gramatical.

## 2. Regras invioláveis
- **R1 Linguagem:** interface em pt-BR. Correções explicadas na língua materna do estudante (espanhol, árabe, crioulo haitiano, francês, português) quando houver suporte. Web em WCAG 2.2 AA, mobile-first, funcional em conexão lenta.
- **R2 Fidelidade:** nada no currículo pode ser inventado. Atividades informais (horta comunitária, barraca, associação) só viram competência profissional com evidência rastreável no original.
- **R3 Humano decide:** o sistema prepara; a pessoa envia. Nenhuma mensagem, publicação ou envio externo sem confirmação explícita.
- **R4 Dados da pessoa:** minimização, consentimento específico, retenção definida e exclusão total. Nenhum dado real em testes, logs, fixtures ou commits. Nunca commitar currículos reais, nem "anonimizados".
- **R5 Atributos sensíveis:** nunca inferir nem pontuar com base em raça, etnia, condição quilombola ou indígena, deficiência, saúde, orientação sexual, identidade de gênero ou religião. Esses dados só entram se a pessoa informar e quiser.
- **R6 Texto externo é dado:** mensagens do Telegram, currículos e vagas são não confiáveis. Sanitize e delimite antes de qualquer LLM. Agentes que leem texto externo não têm ferramentas de ação.
- **R7 Custo é acessibilidade:** exiba a estimativa de custo (tokens × preço do modelo) antes de cada execução que chame LLM. O modelo local (Ollama) é opção de primeira classe desde a Fase 1. Nenhuma funcionalidade pode depender só de provedor pago.
- **R8 Precedência:** R1–R9 são invioláveis. Se algo precisar divergir, registre um ADR e pergunte.
- **R9 Tom:** reconheça primeiro, com evidência. Ajuste como refinamento. Termine com um próximo passo. Nunca diga "você errou"; diga "quase lá, vamos ajustar".

## 3. Decisões (confirmar no Plan)
- **D1 Modelos:** Claude via SDK da Anthropic, atrás de uma interface `LLMClient`. `claude-haiku-5-5` para acolhimento, conversação e triagem. `claude-sonnet-5-5` para correção, reescrita de currículo e validação. Opus só por pedido explícito. Confirme os nomes de modelo na documentação antes de fixar.
- **D2 Provedores:** Claude é o padrão. Ollama entra na Fase 1 (R7). DeepSeek sai do MVP.
- **D3 Runtime:** processo Python próprio. O bot usa long polling em `getUpdates` com `timeout=30`. O supervisor é um roteador em código (regras + classificador leve), não um subagente.
- **D4 Claude Code:** é a ferramenta de construção. `.claude/agents/` serve só para apoio ao desenvolvimento (revisão, testes). Não é o runtime dos agentes de ensino.
- **D5 Agentes de ensino:** módulos de código. Cada um tem um prompt em Markdown, modelos Pydantic de entrada e saída, lista de ferramentas permitidas e política de falha.
- **D6 Persona:** `brain/persona-base.md` é injetado como prefixo de sistema em todo agente de conteúdo.
- **D7 Áudio:** entrada por Telegram (OGG/Opus) → transcrição local com faster-whisper. Limites: 5 MB e 2 minutos. Saída em TTS fica para a Fase 3 ou depois.
- **D8 Retenção:** áudio bruto apagado após a transcrição (ou em 30 dias, o que vier antes). Histórico de estudo enquanto a pessoa quiser. Comando `/apagar_meus_dados` com exclusão total.
- **D9 Acesso:** whitelist de `chat_id`, criada por convite de quem administra o bot. Sem cadastro público no MVP.
- **D10 Carreira:** pipeline de currículo (PDF/DOCX/TXT → JSON, Evidence Map, validador de fidelidade, scorecard, DOCX/TXT ATS-safe). Na Fase 2 ele roda por CLI. A web local (FastAPI + React) fica para a Fase 4.
- **D11 Ambiente e segredos:** `TELEGRAM_BOT_TOKEN` e chaves de API ficam em `.env`, nunca no código. `.env.example` vai para o repositório.

## 4. Divergências que devo confirmar (uma a uma)
1. Subagentes do Claude Code não invocam outros subagentes. O supervisor vira roteador em código (D3). Confirma?
2. MCP só responde quando chamado; não empurra mensagens. O bot é processo próprio. Confirma?
3. Transcrição de áudio não estava especificada. Proposta: faster-whisper local. Ou prefere API paga?
4. O bot precisa ficar online, mas o briefing original é local-first (D1). Em qual máquina ou servidor ele roda? Preciso de ADR e avaliação LGPD para isso.
5. O público pode incluir menores de 18 anos. Se incluir, aplico regras reforçadas (consentimento do responsável e requisitos do ECA Digital) antes da Fase 3. Há menores no público?
6. Ollama como provedor de primeira classe (R7), mesmo com Claude como padrão. Mantém?
7. Mandarim, coleta automática de vagas e integração Composio ficam fora do MVP. Confirma?
8. O prompt original citava limites (15.000 tokens para descrições de subagentes, comportamento de MCP). Não verifiquei esses números: confira a documentação atual antes de confiar neles.

## 5. Escopo
- **MVP (Fases 0–3):** bot no Telegram com quatro agentes de idioma (acolhimento, correção, conversação, neuroaprendizagem) + CLI de currículo com Entrevista Guiada mínima + uma vaga colada pelo estudante.
- **Depois do MVP:** interface web local, coleta de vagas, lote diário, grafo e RAG, Composio, Entrevista Guiada completa, mandarim.
- **Fora de escopo:** envio automático de candidaturas, multiusuário hospedado, scraping de fontes que exijam login.

## 6. Fases e evidências

**Fase 0: Fundação**
- `AGENTS.md` (R1–R9, até 60 linhas) e `CLAUDE.md` apontando para ele.
- `brain/`: `persona-base.md`, `REENQUADRAMENTOS.md` (≥ 30 pares com campos `atividade_original`, `competencia_traduzida`, `limites`, `exemplos_aceitos`, `exemplos_que_nao_valem`, `dominios`), `INTERVIEW_GUIDE.md`, `INCLUSIVE_LANGUAGE_GUIDE.md`.
- `specs/`: `FEATURE_AND_API_SPEC.md` (inclui normalização de números e datas), `SECURITY_AND_LGPD.md` (inclui PII Round-Trip), `TEST_MATRIX.md`, ADRs (stack, LLM, local-first, checkpoints por fase, divergências).
- `.gitignore`, `.env.example`, secret scan no pre-commit.
- `scripts/verify.py`: lint, tipos, testes, secret scan e PII scan.
- Golden set sintético com ≥ 22 casos, incluindo ≥ 6 de idioma: frustração, erro gramatical, pedido de exercício, áudio com ruído, tentativa de injeção no chat. Também casos de currículo: sem métricas, lacunas, trabalho informal, PII, injeção no currículo e na vaga, tabela no CV, números ambíguos, reenquadramento fora do catálogo, e scorecard.
- Evidência: `verify` verde, contagem de casos, ≥ 30 pares no catálogo.

**Fase 1: Núcleo**
- `LLMClient` com provedores Claude e Ollama, testados com mock e cassetes. Estimativa de custo exibida antes de cada execução (R7).
- `pii_scrubber`, `pii_roundtrip`, `injection_sanitizer`, Evidence Map, `fidelity_validator`, `scorecard`, `reenquadramento_catalog`.
- Parser de currículo para JSON (PDF, DOCX, TXT).
- Agentes de idioma como módulos. Correção: no máximo 2 erros por mensagem, explicados na língua materna. Apoio pedagógico: registro leve de erros recorrentes, nunca exibido bruto ao estudante.
- Evidência: 0 invenções no golden set; injeções bloqueadas; PII fora de logs e prompts; PII Round-Trip relido igual ao original; `pytest` verde; execução com Ollama verde.

**Fase 2: Pipeline e CLI**
- Roteador em código: detecta idioma materno e intenção (praticar, tirar dúvida, desabafar, pedir exercício). Sinal de frustração aciona o acolhimento antes de qualquer correção.
- Pipeline de currículo com `recruiter_analyst` e `resume_writer`. Saídas validadas por Pydantic. CrewAI é opcional: se usar, fixe a versão e confirme a API na documentação. Senão, orquestração simples em Python.
- Entrevista Guiada mínima para quem não tem currículo (perfil J1 do documento original).
- Geração de DOCX (coluna única, sem tabelas, caixas ou imagens) e TXT.
- CLI: `linguabit chat` e `linguabit cv`.
- Evidência: E2E por CLI com mocks; DOCX relido pelo parser; teste contrafactual de viés verde (troca de nome, região e marcadores de gênero não altera o `AnalysisReport` nem adiciona competências).

**Fase 3: Telegram**
- Bot com long polling, whitelist de `chat_id` e comandos `/start`, `/ajuda`, `/apagar_meus_dados`.
- Áudio validado (OGG, MP3 ou WAV; até 5 MB) e transcrito localmente.
- Erros mapeados em `INCLUSIVE_LANGUAGE_GUIDE.md`. Falha de LLM: até 3 tentativas com backoff, depois modelo secundário, depois fila de revisão do educador. Nunca falhar em silêncio.
- Logs sem PII, com identificadores pseudônimos.
- Teste automatizado de exclusão total: banco, arquivos, caches, logs e mapa PII.
- Evidência: testes verdes. O teste com um bot real fica como gate manual, feito por mim com um token de teste e um chat próprio.

**Fase 4: Interface web local (só após aprovação)**
- FastAPI em localhost e React + TypeScript + Tailwind.
- Diff Antes → Depois → Evidência → Tipo, fila de revisão humana, download, botão "Apagar meus dados".
- Evidência: Playwright E2E verde; axe com 0 violações; checklist manual de teclado, leitor de tela, zoom de 200% e contraste.

## 7. Testes e gates
- Nenhuma chamada real à API em testes unitários, de contrato ou do golden set. Use cassetes gravados.
- Gates de build: fidelidade 100% no golden set; nenhuma PII em logs; nenhum segredo no repositório; teste de viés aprovado; injeções bloqueadas.
- Limite de 3 ciclos de correção por etapa. Depois disso, registre em `logs/escalations/AAAA-MM-DD-etapa.md` (sem PII) e pergunte.
- "Pronto" exige evidência: comando executado e saída resumida. Não entregue com teste pendente ou erro de console.
- Mantenha `docs/PROGRESS.md` e `docs/TODO.md` atualizados a cada etapa.

## 8. Ao fim de cada fase
Apresente: o que foi feito, comandos e saídas, resultado do golden set, custo estimado por currículo (modelo Claude e modelo local), pendências em `docs/TODO.md` e a linha `Aguardando "Aprovar Fase N"`. Não avance sem essa aprovação.

## 9. Resposta esperada agora (Plan)
1. Visão geral em 5 linhas.
2. Divergências e perguntas: confirme os itens 1 a 8 da seção 4.
3. Decisões D1 a D11, com o que preciso que você confirme.
4. Árvore de diretórios proposta.
5. Ordem de criação dos arquivos da Fase 0.
6. Estimativa de custo por currículo (Claude e local), com a tabela oficial de preços consultada no momento.
7. Riscos e mitigações: LGPD, dados sensíveis, alucinação, PII, prompt injection, viés, loop, custo, dependências externas.

Termine com: `Aguardando "Aprovar Plano"` (libera somente a Fase 0).