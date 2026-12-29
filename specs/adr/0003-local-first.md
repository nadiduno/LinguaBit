# ADR-0003: Local-first e hospedagem do bot

- **Status:** aceita (provisória: rever antes de usuários reais em volume)
- **Data:** 2026-12-15
- **Complementada por:** ADR-0008 (web de demonstração na Vercel, só com dados sintéticos) e ADR-0011 (bot em servidor na nuvem, fase de teste)

## Contexto
O briefing é local-first, mas o bot do Telegram precisa estar ligado para responder. A pessoa responsável
decidiu que, por enquanto, tudo roda no computador dela.

## Decisão
- Bot, banco local, arquivos de áudio e transcrição ficam **no computador da pessoa responsável**.
- Dados saem da máquina em dois pontos apenas:
  1. **Telegram:** as mensagens já transitam pelos servidores do Telegram, por escolha do estudante.
  2. **Anthropic:** o texto enviado ao LLM, **depois** do `pii_scrubber` (nomes, documentos, contatos e
     endereços trocados por marcadores). O áudio nunca sai da máquina: é transcrito localmente.
- Sem crédito ou sem internet para a API, o `OllamaClient` processa tudo localmente.
- Disco: pasta `data/` (fora do git). Recomendado: disco com criptografia (BitLocker indisponível no
  Windows 10 Home; usar a "Criptografia de dispositivo", se o hardware suportar, ou VeraCrypt).

## Avaliação LGPD resumida
- **Controladora:** a pessoa responsável pelo projeto. **Operadores:** Anthropic (processamento de texto)
  e Telegram (canal escolhido pelo estudante).
- **Base legal:** consentimento específico (art. 7º, I) para estudo e para o currículo, separadamente.
- **Transferência internacional (art. 33):** Anthropic e Telegram processam fora do Brasil. O consentimento
  informa isso em linguagem simples, e a minimização (scrubber) reduz o que é enviado.
- **Dados sensíveis (art. 11):** não coletados nem inferidos (R5). Se a pessoa contar por vontade própria,
  o dado não é usado em pontuação e é removido antes do LLM sempre que possível.
- **Direitos do titular:** `/apagar_meus_dados` faz exclusão total (D8), com teste automatizado.
- Detalhes em `specs/SECURITY_AND_LGPD.md`.

## Consequências
- O bot fica offline quando o computador está desligado; as mensagens aguardam no Telegram e são
  processadas ao religar (o `/start` informa isso).
- Antes de abrir para mais pessoas, rever este ADR (VPS no Brasil, backup, disponibilidade).
- Público só de maiores de 18 anos: o `/start` pede uma confirmação simples de maioridade, sem documento.
