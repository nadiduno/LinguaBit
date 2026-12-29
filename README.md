<div align="center">

# LinguaBit

**Idioma e carreira para quem recomeça no Brasil.**
Português para não nativos, inglês para TI e um currículo fiel à trajetória real, para migrantes,
pessoas refugiadas, comunidades ribeirinhas da Amazônia e quilombolas.

[![CI/CD](https://github.com/nadiduno/LinguaBit/actions/workflows/ci.yml/badge.svg)](https://github.com/nadiduno/LinguaBit/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/deps-uv-DE5FE9?logo=astral&logoColor=white)](https://docs.astral.sh/uv/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![mypy strict](https://img.shields.io/badge/mypy-strict-2A6DB2)](https://mypy.readthedocs.io/)
[![pytest](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)](https://docs.pytest.org/)
[![Pydantic v2](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-FAB040?logo=pre-commit&logoColor=white)](https://pre-commit.com/)
<br>
[![LLM: Claude Haiku 5.5](https://img.shields.io/badge/LLM-Claude%20Haiku%205.5-D97757?logo=anthropic&logoColor=white)](specs/adr/0002-llm-providers.md)
[![Fallback: Ollama · Gemini free](https://img.shields.io/badge/fallback-Ollama%20%C2%B7%20Gemini%20free-555)](specs/adr/0007-gemini-free-tier.md)
[![LGPD](https://img.shields.io/badge/LGPD-privacy%20by%20design-2E7D32)](specs/SECURITY_AND_LGPD.md)
[![Status](https://img.shields.io/badge/status-MVP%20completo%20(Fases%200%E2%80%933)-22C55E)](docs/PROGRESS.md)

</div>

---

## Sumário
- [Por que existe](#por-que-existe)
- [O orquestrador e os agentes](#o-orquestrador-e-os-agentes)
- [Arquitetura](#arquitetura)
- [Segurança e privacidade](#segurança-e-privacidade)
- [Avaliação e qualidade](#avaliação-e-qualidade)
- [Como rodar](#como-rodar)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Roteiro](#roteiro)
- [Como contribuir](#como-contribuir)

## Por que existe
Quem chega ao Brasil costuma carregar anos de trabalho que não cabem num currículo tradicional:
venda por encomenda, cuidado de pessoas, mediação na comunidade. E carrega também o medo de "falar
como estrangeira" numa entrevista. O LinguaBit junta as duas pontas:

1. **Aprender o idioma** com correções gentis, explicadas na língua materna.
2. **Praticar a entrevista** sem julgamento.
3. **Montar um currículo fiel**: cada linha aponta para um trecho do que a pessoa contou.
   Nada é inventado.

O público é de pessoas adultas (18+). A interface fala pt-BR simples e acolhedor.

## O orquestrador e os agentes

> O LinguaBit não usa um "LLM supervisor". **A orquestração é código**: previsível, testável e
> barata. Os modelos de linguagem fazem só o que só eles sabem fazer: conversar, explicar e
> escrever.

### ⭐ Roteador (orquestrador em código)
Decide **quem responde** a cada mensagem a partir da intenção (praticar, tirar dúvida, desabafar,
pedir exercício, currículo, apagar dados) e da língua materna.
**Sinal de frustração vai sempre para o acolhimento antes de qualquer correção.**

### ⭐ Agentes de idioma (Fase 1)
| Agente | O que faz | Garantias em código |
|---|---|---|
| **Acolhimento** (`welcome`) | Recebe quem está nervosa ou cansada, valida o sentimento e pergunta se quer continuar | Nunca corrige; resposta vazia vai para revisão |
| **Correção** (`correction`) | Reconhece o que está certo e ajusta **no máximo 2** erros, explicados na língua materna | Os demais erros vão só para o apoio pedagógico; o idioma da explicação é conferido |
| **Conversação** (`conversation`) | Pratica situações do dia a dia e de entrevista | Nível ajustado; nunca fala de atributos sensíveis |
| **Neuroaprendizagem** (`neurolearning`) | Monta até 5 exercícios curtos sobre os erros recorrentes | O registro de erros nunca é mostrado bruto à pessoa |

### ⭐ Agentes de carreira
| Agente | O que faz | Garantias em código |
|---|---|---|
| **Analista de recrutamento** (`recruiter_analyst`) | Lê o relato e aponta competências, reenquadramentos do catálogo e perguntas | Só cita evidências existentes; ids fora do catálogo são descartados; nunca pergunta sobre atributos sensíveis |
| **Redator de currículo** (`resume_writer`) | Escreve as linhas do currículo em pt-BR ou inglês | Cada linha passa pelo validador de fidelidade; as reprovadas aparecem para a pessoa, nunca somem |

Todo agente segue o mesmo contrato: persona compartilhada (**Suze**, com cache de prompt), prompt em
Markdown, entrada e saída em **Pydantic** com JSON Schema, **nenhuma ferramenta de ação** e uma
política de falha explícita.

## Arquitetura

```mermaid
flowchart LR
    U([Pessoa]) -->|texto · áudio| IN[CLI · Telegram]
    IN --> S[Sanitizador de injeção<br/>+ scrubber de PII]
    S --> R{{Roteador<br/>em código}}
    R -->|frustração / desabafo| W[Acolhimento]
    R -->|prática| C[Correção]
    R -->|dúvida| V[Conversação]
    R -->|exercício| N[Neuroaprendizagem]
    R -->|currículo| P[[Pipeline de currículo]]
    W & C & V & N --> Q[Checagens de qualidade<br/>tom · idioma · R5 · marcadores]
    Q -->|ok| OUT[Restaura dados<br/>e responde]
    Q -->|falha| RQ[(Fila de revisão<br/>da educadora)]
```

### Cadeia de provedores (nunca falha em silêncio)

```mermaid
flowchart LR
    E[Estimativa de custo<br/>R7] --> H[Claude Haiku 5.5<br/>3 tentativas · backoff]
    H -->|falhou| SO[Claude Sonnet 5.5]
    H -->|sem crédito| O
    SO -->|falhou| O[Ollama local]
    O -->|falhou| G[Gemini<br/>plano gratuito]
    G -->|falhou| RQ[(Fila de revisão)]
```

`LLM_PROVIDER` no `.env` escolhe onde a cadeia começa:

| Valor | Cadeia |
|---|---|
| `auto` (padrão) | a do diagrama; sem `ANTHROPIC_API_KEY`, começa no Ollama |
| `anthropic` | Haiku → Sonnet → Gemini |
| `ollama` | Ollama → Gemini |
| `gemini` | só Gemini (sem crédito na Anthropic e sem GPU para o Ollama) |

### Pipeline de currículo

```mermaid
flowchart LR
    A[PDF · DOCX · TXT<br/>ou Entrevista Guiada] --> SP[Separa dados pessoais<br/>do relato]
    SP --> SC[Scrubber de PII]
    SC --> EM[Evidence Map<br/>ev-001, ev-002…]
    EM --> RA[recruiter_analyst]
    RA --> RW[resume_writer]
    RW --> FV{Validador de<br/>fidelidade}
    FV -->|linha sem evidência| BL[Bloqueada e mostrada]
    FV -->|ok| SCO[Scorecard da vaga]
    SCO --> RT[Restaura dados] --> DOC[DOCX · TXT<br/>coluna única, ATS-safe]
```

Os dados pessoais (nome, contatos, cidade, pronomes) são separados **antes** da análise e só voltam
no documento final. Assim, trocar nome, região ou gênero não muda a análise (teste contrafactual de
viés).

### Decisões de arquitetura
| ADR | Decisão |
|---|---|
| [0001](specs/adr/0001-stack.md) | Python 3.12 (ADR-0008), uv, Pydantic, python-docx; orquestração em código |
| [0002](specs/adr/0002-llm-providers.md) | Claude Haiku 5.5 como padrão, Sonnet 5.5 como secundário, Ollama sem crédito |
| [0003](specs/adr/0003-local-first.md) | Local-first: dados no computador de quem administra |
| [0004](specs/adr/0004-phase-checkpoints.md) | Entrega por fases, cada uma aprovada com evidência |
| [0005](specs/adr/0005-divergences.md) | Divergências exigem ADR e pergunta |
| [0006](specs/adr/0006-gemini-fallback.md) | Gemini como último recurso, depois do Ollama |
| [0007](specs/adr/0007-gemini-free-tier.md) | Gemini no plano gratuito: sem custo, recebe só texto sem dados pessoais e o risco fica documentado |
| [0008](specs/adr/0008-vercel-demo.md) | Demonstração na Vercel só com dados sintéticos, servidor sem estado; bot continua local |
| [0009](specs/adr/0009-ci-cd.md) | CI/CD no GitHub Actions: verificação completa em todo push e PR; deploy na Vercel só com CI verde |
| [0010](specs/adr/0010-voice-replies.md) | Respostas em áudio no bot: Gemini TTS gratuito agora, ElevenLabs quando houver financiamento |
| [0011](specs/adr/0011-bot-cloud-hosting.md) | Bot em servidor gratuito na nuvem (Oracle, São Paulo), para testes |

## Segurança e privacidade
O projeto segue nove regras invioláveis ([AGENTS.md](AGENTS.md)). As mais importantes viram código e
teste:

| Regra | Como é garantida |
|---|---|
| **R2 Fidelidade** | Evidence Map + `fidelity_validator`: bloqueia linha sem evidência, número sem fonte, cargo ou diploma inflado, reenquadramento fora dos limites do catálogo e pedidos ("coloca que eu fui gerente") usados como evidência |
| **R4 Dados pessoais** | Scrubber troca nome, CPF, RNM, e-mail, telefone, endereço e nascimento por marcadores **antes** do LLM; o round-trip devolve o texto idêntico; pre-commit com PII scan e detect-secrets |
| **R5 Atributos sensíveis** | Menções a religião, saúde, deficiência, etnia, orientação sexual ou identidade de gênero são mascaradas; respostas que falam disso são bloqueadas; requisitos discriminatórios de vagas são ignorados no scorecard |
| **R6 Texto externo é dado** | Sanitizador remove texto oculto, delimitadores falsos e pedidos de "ignore as instruções"; o conteúdo vai delimitado em `<texto_externo>`; agentes que leem texto externo não têm ferramentas |
| **R7 Custo** | Estimativa (tokens × preço) antes de cada chamada, mostrada a quem administra |
| **Gemini gratuito** | Último recurso, sem custo, **por enquanto só para teste**. Recebe só texto sem dados pessoais; mesmo assim, o Google pode usá-lo em treino e pessoas podem lê-lo. Quem administra vê um aviso a cada início ([ADR-0007](specs/adr/0007-gemini-free-tier.md)) |
| **R9 Tom** | "Você errou" e "está errado" são bloqueados; no máximo 2 correções por mensagem |

Mais detalhes em [SECURITY_AND_LGPD.md](specs/SECURITY_AND_LGPD.md). Segredos ficam só no `.env`
(nunca versionado); o modelo está em [`.env.example`](.env.example).

## Avaliação e qualidade
Seguimos as práticas de avaliação da comunidade de ciência de dados: conjunto de referência fixo,
execuções reprodutíveis e revisão humana registrada.

- **Golden set sintético** (`tests/golden/`): 27 casos (12 de idioma e 15 de currículo), todos com
  pessoas fictícias, com o que cada resposta **deve** e **não deve** fazer.
- **Catálogo de reenquadramentos** (`brain/REENQUADRAMENTOS.md`): 32 pares aprovados com limites e
  contraexemplos.
- **Cassetes**: os testes nunca chamam a API real; as respostas são reproduzidas a partir de
  gravações.
- **Avaliação ao vivo** (`scripts/eval_language_live.py`): roda os casos de idioma no provedor real,
  com custo estimado e confirmação antes de gastar.

### Primeira avaliação real (2026-12-16)
| Modelo | Validação automática | Revisão humana | Custo |
|---|---|---|---|
| `qwen3:4b` local, sem raciocínio | 10/10 | **4/10** | US$ 0 |

A revisão humana encontrou falhas que as checagens não viam: explicação declarada em espanhol mas
escrita em português, resposta vazia em crioulo haitiano e um marcador de dado sensível devolvido
sem colchetes, seguido de uma pergunta inventada sobre saúde. Cada falha virou uma checagem em
código, e as 10 respostas reais viraram **testes de regressão**: hoje as 6 reprovadas são barradas.
A avaliação do Claude Haiku 5.5 fica para a próxima rodada.

## Como rodar
Pré-requisitos: [uv](https://docs.astral.sh/uv/) (ele instala o Python 3.12).

```powershell
git clone https://github.com/nadiduno/LinguaBit.git
cd LinguaBit
uv sync
Copy-Item .env.example .env   # preencha as chaves que for usar
uv run python scripts/verify.py
```

`verify.py` roda lint (Ruff), formatação, tipos (mypy strict), testes (pytest), secret scan e PII scan.
Saída esperada: `verify: GREEN`.

Avaliação ao vivo (opcional, mostra o custo e pede confirmação):

```powershell
uv run python scripts/eval_language_live.py --provider anthropic --record
uv run python scripts/eval_language_live.py --provider ollama --model qwen3:4b --no-think
```

CLI:

```powershell
uv run linguabit chat --lang es
uv run linguabit cv --interview
uv run linguabit cv --input meu_curriculo.docx --job vaga.txt
```

Bot do Telegram (use um bot de testes; `TELEGRAM_BOT_TOKEN` e `LINGUABIT_PSEUDONYM_KEY` no `.env`).
O acesso é só por convite. No cadastro, a pessoa escolhe o que estuda: português ou inglês para TI
(`/idioma` troca depois); a correção, a conversa, os exercícios e a transcrição do áudio seguem essa
escolha, e a explicação vem na língua materna. Depois de corrigir até 2 pontos, a Suze continua a
conversa na língua estudada, com uma resposta e uma pergunta. Enquanto ouve o áudio ou pensa, o
Telegram mostra "digitando…". Quando a pessoa manda áudio, a Suze responde também em áudio (a
parte da conversa; a correção fica escrita), com o Gemini TTS gratuito e sem dados pessoais no
texto falado; `/voz` liga e desliga ([ADR-0010](specs/adr/0010-voice-replies.md)). Sem crédito na Anthropic e sem GPU, use
`LLM_PROVIDER=gemini`: com o Ollama só no processador, cada mensagem pode esperar vários minutos.

```powershell
uv sync --extra audio              # transcrição local de áudio (faster-whisper)
uv run linguabit admin invite      # código de uso único; a pessoa manda /start CÓDIGO
uv run linguabit bot               # long polling; Ctrl+C desliga
uv run linguabit admin costs       # custos estimados dos últimos 30 dias
```

O bot guarda só o pseudônimo de cada pessoa (nunca o `chat_id`), a língua materna e os tipos de erro
mais comuns. O texto das mensagens não é guardado, e o áudio é apagado logo depois da transcrição.
`/apagar_meus_dados` apaga tudo, e um teste confere cada byte da pasta `data/`.

Bot em um servidor gratuito, sem depender do seu computador: roteiro em
[`deploy/README.md`](deploy/README.md) ([ADR-0011](specs/adr/0011-bot-cloud-hosting.md)).

Web local (precisa do [Node.js](https://nodejs.org/); abre só neste computador, em `127.0.0.1`):

```powershell
cd web
npm ci                             # dependências da interface (uma vez)
npm run build                      # compila a interface em web/dist
cd ..
uv run linguabit web               # abra http://127.0.0.1:8765 ; Ctrl+C desliga
```

A página mostra o custo estimado antes de chamar o modelo. Depois mostra cada linha do currículo
como Antes → Depois → Evidência → Tipo; você decide quais linhas ficam e baixa o DOCX ou o TXT só com
elas. O servidor não guarda nada: o resultado fica só na página, assinado, e some em "Apagar meus
dados" ou ao fechar. Use `--port` para outra porta.

Demonstração pública na Vercel ([ADR-0008](specs/adr/0008-vercel-demo.md)): só histórias
fictícias do golden set, sem campo de texto livre nem envio de arquivo, com código de acesso e só o
Gemini gratuito. Para publicar:

1. Na Vercel, importe o repositório (a configuração está em `vercel.json`; a entrada é `src/app.py`).
   Os deploys automáticos da Vercel pelo Git ficam desligados: quem publica é o GitHub Actions,
   só com o CI verde ([ADR-0009](specs/adr/0009-ci-cd.md)).
2. Em *Settings → Environment Variables* da Vercel, defina:
   - `GEMINI_API_KEY`;
   - `LINGUABIT_DEMO_CODE`: o código que você passa às pessoas (8 caracteres ou mais);
   - `LINGUABIT_SIGNING_KEY`: 32 caracteres aleatórios ou mais. Para gerar:
     `uv run python -c "import secrets; print(secrets.token_hex(32))"`;
   - `LINGUABIT_ALLOWED_HOSTS`: o domínio da demonstração, por exemplo `linguabit.vercel.app`;
   - `LINGUABIT_DEMO_DAILY_LIMIT` (opcional, padrão 30 currículos por dia).
3. Sem uma dessas variáveis, a demonstração não liga, de propósito.
4. No GitHub, em *Settings → Secrets and variables → Actions*:
   - segredos `VERCEL_TOKEN` (criado em vercel.com, *Account Settings → Tokens*), `VERCEL_ORG_ID`
     e `VERCEL_PROJECT_ID` (em *Project Settings → General* da Vercel, ou no arquivo
     `.vercel/project.json` depois de `npx vercel link`);
   - variável `DEMO_URL` (opcional), por exemplo `https://linguabit.vercel.app`, para o teste
     rápido depois do deploy.
5. A partir daí, cada push na `main` com o CI verde publica a demonstração. Sem os segredos, o CI
   roda e o deploy é pulado com um aviso.

CI/CD (`.github/workflows/ci.yml`): todo push e pull request roda `verify.py --e2e` no Linux
(lint, tipos, testes, secret scan, PII scan, build e Playwright + axe). Nenhum teste chama modelo
real.

Testes da web no navegador (Playwright + axe, WCAG 2.2 AA), local e demonstração:

```powershell
cd web
npx playwright install chromium    # uma vez
cd ..
uv run python scripts/verify.py --e2e
```

## Estrutura do repositório
```text
LinguaBit/
├── .github/          # CI/CD (GitHub Actions)
├── brain/            # persona Suze, catálogo de reenquadramentos, guias e perfis sintéticos
├── docs/             # prompt mestre, progresso e pendências
├── specs/            # especificação, segurança e LGPD, matriz de testes, ADRs
├── src/linguabit/
│   ├── agents/       # agentes, prompts em Markdown e checagens de qualidade
│   ├── bot/          # bot do Telegram, áudio, armazenamento e exclusão
│   ├── career/       # Evidence Map, fidelidade, scorecard, normalização, parser
│   ├── llm/          # LLMClient, provedores, preços e política de falha
│   ├── pedagogy/     # registro de erros recorrentes (só categorias)
│   ├── safety/       # scrubber de PII, sanitizador de injeção, pseudônimos
│   └── web/          # API FastAPI local (só 127.0.0.1)
├── scripts/          # verify, PII scan e avaliação ao vivo
├── tests/            # unitários, contrato, agentes, golden set e cassetes
└── web/              # interface React + TypeScript e testes Playwright
```

## Roteiro
| Fase | Entrega | Status |
|---|---|---|
| 0 · Fundação | Regras, specs, ADRs, golden set, verify | ✅ Aprovada |
| 1 · Núcleo | LLMClient, segurança, Evidence Map, fidelidade, agentes de idioma | ✅ Aprovada |
| 2 · Pipeline e CLI | Roteador, pipeline de currículo, Entrevista Guiada, DOCX/TXT, CLI, teste de viés | ✅ Aprovada |
| 3 · Telegram | Bot com convite, áudio transcrito localmente, exclusão total de dados | ✅ Aprovada (teste com bot real em andamento) |
| 4 · Web local | FastAPI + React, diff com evidência, acessibilidade WCAG 2.2 AA | ✅ Aprovada (falta o checklist manual de acessibilidade) |
| 5 · Demonstração na Vercel | Só histórias fictícias, servidor sem estado, código de acesso, Gemini gratuito | ✅ No ar em [linguabit.vercel.app](https://linguabit.vercel.app) (falta o teste de ponta a ponta) |

## Observações: sustentabilidade e dados
O LinguaBit está em **fase de testes**. Por enquanto, o Gemini no plano gratuito é usado só para
testar: com dados sintéticos na demonstração e com as mensagens de quem testa o bot, sempre sem
dados pessoais.

Estamos buscando **escalar o produto** com apoio de **ONGs, empresas e universidades** que possam
financiar o projeto. Com esse apoio, poderemos usar provedores pagos com garantias contratuais de
que os textos não são usados para treinar modelos, e **proteger melhor os dados das pessoas
usuárias**. Na voz, o plano é trocar o Gemini TTS gratuito pelo **ElevenLabs**, com vozes mais
naturais, sotaques variados e frases corrigidas em áudio lento para treinar a pronúncia
([ADR-0010](specs/adr/0010-voice-replies.md)). Quer apoiar? Abra uma issue neste repositório.

## Como contribuir
1. Leia [AGENTS.md](AGENTS.md): as regras R1–R9 vencem qualquer outra instrução.
2. Uma branch por fase ou tema e commits pequenos, em inglês. Textos para a pessoa usuária em pt-BR.
3. **Nunca** use dados reais em testes, logs, fixtures ou commits, nem currículos "anonimizados".
4. Antes de abrir um PR: `uv run python scripts/verify.py` verde.
5. Mudou uma decisão? Escreva um ADR em `specs/adr/`.

## Licença
Ainda não definida (pendência em [docs/TODO.md](docs/TODO.md)).

<div align="center">
<sub>Feito com cuidado para quem está recomeçando. 💛</sub>
</div>
