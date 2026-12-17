# Pendências

## Para a pessoa responsável decidir
- [ ] Escolher a licença do repositório (o README diz "ainda não definida").
- [ ] Revisar os 32 pares do catálogo de reenquadramentos com alguém da área de carreira.
- [ ] Credenciais da Anthropic para a execução real da Fase 1 (`ant auth login` ou `ANTHROPIC_API_KEY`).
- [x] Instalar o Ollama e baixar `qwen3:8b` (2026-12-16).
- [x] `qwen3:4b` baixado (2026-12-16); roda só com `OLLAMA_THINK=false` (cerca de 50 s por caso).
- [ ] Gate "execução com Ollama verde" **não atingido**: revisão humana aprovou 4/10. Decidir se o
  Ollama local fica só como último recurso com revisão humana de toda resposta, ou sai da cadeia
  neste computador.
- [ ] Rodar de novo com o `qwen3:4b` depois das correções para medir quantas respostas passam agora.
- [x] Gemini (ADR-0006) aprovado em 2026-12-16.
- [x] Gemini no plano gratuito, por enquanto só para teste (ADR-0007, 2026-12-17).
- [x] Gemini ao vivo (2026-12-17): 8/10 aprovados na revisão humana, 2 barrados pela verificação
  de língua (ver `docs/PROGRESS.md`).
- [ ] Reforçar no prompt de correção que a explicação inteira vai na língua materna (as 2 falhas
  do Gemini) e repetir a avaliação.
- [ ] Buscar financiamento (ONGs, empresas, universidades) para escalar e passar a um plano pago que
  não use os textos para treino. Rever o ADR-0007 quando houver apoio ou antes de usuárias reais.
- [ ] Antes de usuárias reais: aviso de privacidade e consentimento mencionando o Gemini gratuito
  (se ele continuar na cadeia).
- [ ] Decidir o papel do Ollama neste computador: (a) último recurso com revisão humana de toda
  resposta (recomendado) ou (b) fora da cadeia.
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
- [ ] Rodar o pipeline de currículo com um modelo real (Haiku ou Gemini) sobre os casos `cv-*` e
  revisar à mão; hoje os testes usam respostas simuladas.
- [ ] `linguabit admin invite` e `admin costs` (spec 1.5) ficam para a Fase 3, com a whitelist do bot.
- [ ] `split_header` usa heurística (nome, contatos e linhas curtas no topo); revisar com currículos
  sintéticos de formatos variados.

## Fase 2 (Pipeline e CLI): plano original
- [ ] Roteador em código (língua materna, intenção, frustração antes da correção).
- [ ] `recruiter_analyst` e `resume_writer` sobre o Evidence Map; Entrevista Guiada mínima (J1).
- [ ] DOCX ATS-safe e TXT; CLI `linguabit chat` e `linguabit cv`.
- [ ] Teste contrafactual de viés.

## Depois
- [ ] Rever o ADR-0003 (hospedagem) antes de abrir para mais pessoas.
- [ ] Criptografia do disco onde fica `data/` (Windows 10 Home não tem BitLocker).
