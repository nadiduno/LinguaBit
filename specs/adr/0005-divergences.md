# ADR-0005: Divergências resolvidas no Plan

- **Status:** aceita
- **Data:** 2026-12-15

Registro das respostas da pessoa responsável às divergências levantadas no Plan.

| # | Divergência | Decisão |
|---|---|---|
| 1 | Subagentes do Claude Code não invocam outros subagentes | Supervisor é um roteador em código (D3) |
| 2 | MCP não envia mensagens por iniciativa própria | Bot é processo próprio; `src/mcp_telegram/` virou `src/linguabit/bot/` |
| 3 | Transcrição de áudio | `faster-whisper` local |
| 4 | Onde o bot roda | No computador da pessoa responsável (ADR-0003) |
| 5 | Menores de 18 anos | Não há; público só de adultos. Regras do ECA Digital fora por enquanto |
| 6 | Ollama | Mantido como alternativa sem crédito; Haiku 5.5 é o padrão (ADR-0002) |
| 7 | Mandarim, coleta de vagas, Composio | Fora do MVP |
| 8 | Limites de subagentes (15.000 tokens) | Não verificados; irrelevantes, pois subagentes são só de desenvolvimento (D4) |
| A | Ambiente diferente do prompt (Windows 10, PowerShell 5.1, Python 3.14, sem `uv`) | `uv` + Python 3.11 instalados; scripts compatíveis com PowerShell 5.1 |
| B | Branch `mai` | Renomeada para `main` |
| C | `doc/` × `docs/` | Tudo em `docs/` |
| D | `.claude/skills/linguabit-orchestrator/` | Removida; recriar só se for necessária e só para desenvolvimento |
| E | Exibição de custo no bot | Só para quem administra e na CLI |
| F | Golden set pedia ≥ 6 casos de idioma e listava 5 | Sexto caso: mistura de línguas com crioulo haitiano |
| G | Perfil J1 não estava disponível | Criado `brain/perfis/J1.md` (pessoa fictícia, venezuelana, 5 anos no Brasil) |
| H | Divergência 4 chamava local-first de D1 | Tratado no ADR-0003 |
| I | Qualidade da explicação em crioulo e árabe | Fallback para pt-BR simples com aviso; medir na Fase 1 |
