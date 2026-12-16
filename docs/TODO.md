# Pendências

## Para a pessoa responsável decidir
- [ ] Revisar os 32 pares do catálogo de reenquadramentos com alguém da área de carreira.
- [ ] Credenciais da Anthropic para a execução real da Fase 1 (`ant auth login` ou `ANTHROPIC_API_KEY`).
- [x] Instalar o Ollama e baixar `qwen3:8b` (2026-12-16).
- [ ] `qwen3:8b` não carrega neste computador (7,9 GB de RAM, 0,4 GB livres): decidir se baixamos um
  modelo menor (`qwen3:4b`, cerca de 2,5 GB) para o gate "execução com Ollama verde".
- [ ] Gemini (ADR-0006): aprovar o ADR; se quiser usar, criar a chave num projeto Google Cloud **com
  faturamento ativo** e definir `GEMINI_API_KEY` e `GEMINI_PAID_TIER=true` no `.env`.
- [ ] Confirmar ao vivo no Gemini: `responseJsonSchema` com `$defs`/`$ref`, `thinkingLevel` no flash-lite.

## Fase 1: gates pendentes de execução real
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

## Fase 2 (Pipeline e CLI)
- [ ] Roteador em código (língua materna, intenção, frustração antes da correção).
- [ ] `recruiter_analyst` e `resume_writer` sobre o Evidence Map; Entrevista Guiada mínima (J1).
- [ ] DOCX ATS-safe e TXT; CLI `linguabit chat` e `linguabit cv`.
- [ ] Teste contrafactual de viés.

## Depois
- [ ] Rever o ADR-0003 (hospedagem) antes de abrir para mais pessoas.
- [ ] Criptografia do disco onde fica `data/` (Windows 10 Home não tem BitLocker).
