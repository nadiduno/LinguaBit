# Pendências

## Para a pessoa responsável decidir
- [ ] Escolher a licença do repositório (o README diz "ainda não definida").
- [ ] Revisar os 32 pares do catálogo de reenquadramentos com alguém da área de carreira.
- [ ] Credenciais da Anthropic para a execução real da Fase 1 (`ant auth login` ou `ANTHROPIC_API_KEY`).
- [x] Instalar o Ollama e baixar `qwen3:8b` (2026-12-16).
- [x] `qwen3:4b` baixado (2026-12-16); roda só com `OLLAMA_THINK=false` (cerca de 50 s por caso).
- [x] Gate "execução com Ollama verde" **não atingido** (4/10). Decidido em 2026-12-17: neste
  computador o bot roda com `LLM_PROVIDER=gemini`, sem o Ollama (só CPU: 300 s por tentativa).
- [ ] Rodar de novo com o `qwen3:4b` depois das correções para medir quantas respostas passam agora.
- [x] Gemini (ADR-0006) aprovado em 2026-12-16.
- [x] Gemini no plano gratuito, por enquanto só para teste (ADR-0007, 2026-12-17).
- [x] Gemini ao vivo (2026-12-17): 8/10 aprovados na revisão humana, 2 barrados pela verificação
  de língua (ver `docs/PROGRESS.md`).
- [x] Reforçar no prompt de correção que a explicação inteira vai na língua materna (PR #14:
  exemplos por língua; sonda com 5 frases em espanhol, 5/5).
- [ ] Repetir `eval_language_live.py --provider gemini` com o prompt novo (as 2 falhas antigas).
- [ ] Buscar financiamento (ONGs, empresas, universidades) para escalar e passar a um plano pago que
  não use os textos para treino. Rever o ADR-0007 quando houver apoio ou antes de usuárias reais.
- [ ] Antes de usuárias reais: aviso de privacidade e consentimento mencionando o Gemini gratuito
  (se ele continuar na cadeia).
- [x] Papel do Ollama neste computador: fora da cadeia por enquanto (`LLM_PROVIDER=gemini`,
  2026-12-17). Rever se houver GPU ou crédito na Anthropic.
- [x] Confirmado ao vivo no Gemini: `responseJsonSchema` com `$defs`/`$ref` e `thinkingLevel` no
  flash-lite funcionam (10/10 respostas em JSON válido).

## Fase 1: execução real adiada (fase aprovada sem ela em 2026-12-16)
- [ ] `uv run python scripts/eval_language_live.py --provider anthropic --record` (custo máximo ≈ US$ 0,02).
- [ ] Revisar as respostas reais: tom R9, explicações em crioulo haitiano e árabe.
- [ ] Trocar os cassetes sintéticos pelos gravados em `tests/cassettes/live/` e confirmar os IDs de modelo.
- [ ] `uv run python scripts/eval_language_live.py --provider ollama`.

## Limitações conhecidas (Fase 1)
- O validador de fidelidade é lexical: pega números, cargos e diplomas inflados e frases proibidas do
  catálogo, mas não entende paráfrases. A revisão humana continua obrigatória (R3).
- O scrubber reconhece nomes informados ou apresentados ("meu nome é…"); nomes soltos no meio do texto
  dependem de `known_names` (por exemplo, o cabeçalho do currículo).
- O scorecard é por palavras-chave; serve como triagem, não como nota.

## Fase 2: pendências conhecidas
- [x] Pipeline de currículo com modelo real (Gemini gratuito, 2026-12-17): 17/17 execuções sem
  falha, relatório em `docs/eval/2026-12-17-cv-gemini.md` (`scripts/eval_cv_live.py`).
- [ ] Revisão humana do relatório `docs/eval/2026-12-17-cv-gemini.md` (vereditos em branco).
- [x] Corrigido o que a pré-revisão achou (rodada 2, 2026-12-17): inglês, RQ10 sem evidência,
  RQ01 inteiro, períodos e locais, fora do catálogo sem revisão, scorecard. 2 de 3 ciclos usados.
- [ ] Decidir o efeito colateral: menos reenquadramento (RQ32, RQ11, RQ19 saem com as palavras da
  pessoa) e mais revisão humana (10 de 16). Levar à revisão do catálogo com alguém da área.
- [x] `linguabit admin invite` e `admin costs` (feitos na Fase 3).
- [ ] `split_header` usa heurística (nome, contatos e linhas curtas no topo); revisar com currículos
  sintéticos de formatos variados.

## Fase 3: pendências
- [ ] **Gate manual com bot real**: começou em 2026-12-17 (@Linguabitbot, `LLM_PROVIDER=gemini`;
  andamento no topo de `docs/PROGRESS.md`). Faltam: desabafo, exercício, áudio de mais de 2 min,
  `/foo`, `/apagar_meus_dados` + `APAGAR` e conferir `data/`. Obrigatório antes de pessoas reais.
- [ ] Testar no bot real: `/idioma` → 2 (inglês), texto e áudio em inglês.
- [ ] Testar no bot real a resposta em áudio (mandar áudio em inglês; `/voz` para desligar).
- [ ] Com financiamento: trocar o Gemini TTS pelo ElevenLabs (ADR-0010), cadastrar o preço por
  caractere (R7) e oferecer a frase corrigida em áudio lento para pronúncia.
- [x] Consentimento montado a partir da configuração real (2026-12-18): cita os provedores na ordem,
  o aviso do Gemini gratuito e a voz só quando valem.
- [ ] Versão do consentimento: quem aceitou o texto antigo (que citava a Anthropic) não aceitou o
  novo. Guardar a versão aceita e pedir de novo quando ela mudar, antes de outras pessoas usarem. Decidir o texto (fixo ou
  conforme o provedor configurado) antes de qualquer pessoa além da responsável usar o bot.
- [ ] Casos de inglês para TI no golden set e na avaliação ao vivo (hoje só português).
- [x] Áudio recusado por baixa confiança: faixa intermediária 0,45–0,6 responde e mostra "I heard"
  (2026-12-18).
- [ ] Ajustar `CONFIDENT` e `LOW_CONFIDENCE` com as confianças registradas no log
  (`event: audio`, campo `confidence`) depois de mais testes com sotaque. Repetir falando português
  devagar, anotar o que o bot devolveu e decidir se o limite 0,6 ou o modelo (`small`) mudam.
- [ ] `scripts/verify.py` quebra no Windows quando a saída de uma etapa tem caracteres que o
  console não decodifica (`None + str`); ler a saída como UTF-8.
- [x] Transcrição instalada e medida (2026-12-17): `small` 31 s e `base` 10 s para 65 s de áudio
  (ver `docs/PROGRESS.md`). Padrão: `small`, que acerta mais.
- [ ] No gate manual, testar fala real com sotaque (espanhol, crioulo, árabe) e decidir entre
  `small` (mais preciso) e `base` (3x mais rápido) em `WHISPER_MODEL`.
- [ ] Textos de consentimento e ajuda também na língua materna (hoje só pt-BR; R1, SECURITY §2).
- [ ] Segundo consentimento (carreira) quando o currículo entrar no bot; hoje o bot só orienta.
- [ ] Limite diário de mensagens por pessoa, para controlar custo (R7).
- [ ] Notificar quem administra pelo Telegram quando algo entra na fila de revisão (hoje: console e
  `data/review_queue.jsonl`).
- [ ] Nível de português fixo em B1 no bot; deixar a pessoa escolher ou estimar.

## Fase 4: pendências
- [ ] **Checklist manual de acessibilidade** (teclado, NVDA, zoom 200%, contraste): fase
  aprovada sem ele em 2026-12-17; obrigatório antes de qualquer pessoa real usar a web. Roteiro em
  `docs/PROGRESS.md`.
- [ ] Rodar a web com um modelo real (Gemini, dados sintéticos) e revisar o resultado à mão.

## Fase 5: demonstração na Vercel (ADR-0008)
- [x] ADR-0008 aceito (2026-12-17).
- [ ] Conferir nos termos da Vercel se o plano Hobby permite o uso do projeto (pessoal ou não
  comercial) e se a região São Paulo (`gru1`) pode ser escolhida no Hobby.
- [x] Python 3.12 (2026-12-17).
- [x] Servidor sem estado com resultado assinado; modo demonstração só com casos sintéticos.
- [x] Código de acesso, hosts configuráveis, limite diário, `vercel.json`.
- [x] Deploy na Vercel (2026-12-17): https://linguabit.vercel.app; a interface carrega e as
  proteções respondem (ver `docs/PROGRESS.md`).
- [ ] Rodar uma história de ponta a ponta com o código de acesso (montar, baixar, apagar) e
  conferir que nenhum texto aparece nos logs da Vercel. Obrigatório antes de divulgar.
- [ ] Ver se o plano Hobby permite a região São Paulo (`gru1`) para a função (hoje `iad1`).
- [ ] O limite diário é por instância da função: com várias instâncias, o total pode passar dele.
  A cota do Gemini gratuito continua sendo o teto real.

## CI/CD (ADR-0009)
- [x] Variável `DEMO_URL` criada no GitHub (2026-12-17).
- [ ] **Criar os segredos `VERCEL_TOKEN`, `VERCEL_ORG_ID` e `VERCEL_PROJECT_ID`** no GitHub (aba
  *Secrets*, roteiro no README). Sem eles, nenhuma mudança na `main` vai ao ar.
- [ ] Apagar o ambiente `DEMO_URL` criado por engano em *Settings → Environments*.
- [ ] Opcional: exigir aprovação manual no ambiente `production` (*Settings → Environments*).
- [ ] Opcional: proteger a `main` exigindo o check "verify" verde antes do merge.

## Depois
- [ ] Rever o ADR-0003 (hospedagem) antes de abrir para mais pessoas.

## Bot na nuvem (ADR-0011)
- [x] ADR-0011 aceito (2026-12-29).
- [ ] Criar a conta e a VM na Oracle e rodar `deploy/setup.sh` (roteiro em `deploy/README.md`).
- [ ] No servidor: medir o tempo de transcrição, conferir a memória e testar texto, áudio, voz,
  reinício da VM e `/apagar_meus_dados`.
- [ ] Criptografia do disco onde fica `data/` (Windows 10 Home não tem BitLocker).
