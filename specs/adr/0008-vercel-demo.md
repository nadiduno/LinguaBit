# ADR-0008: Web de demonstração na Vercel

- **Status:** aceita ("aceito o ADR-0008, começa a Fase 5", 2026-12-17)
- **Data:** 2026-12-17
- **Complementa:** ADR-0003. O bot e a web local continuam no computador da pessoa responsável.
- **Altera:** "multiusuário hospedado" fora de escopo (`docs/PROMPT-MESTRE.md` §5), só para esta
  demonstração (R8).

## Contexto
Em 2026-12-17 a pessoa responsável decidiu publicar a web na Vercel, no plano gratuito (Hobby),
com três escolhas:
1. o resultado do currículo fica **no navegador**, não num banco;
2. a primeira versão publicada é **só demonstração**, sem pessoas reais;
3. o **bot continua no computador** dela.

Documentação da Vercel consultada em 2026-12-17 (rever antes de cada mudança de plano):
- FastAPI tem suporte direto: uma instância `app`, com entrada indicada em `pyproject.toml`
  (`[tool.vercel] entrypoint`). Roda como uma função.
- Python aceito: 3.12 (padrão), 3.13, 3.14 e 3.15. **O 3.11, usado hoje no projeto, não está na lista.**
- Hobby: corpo da requisição até 4,5 MB; até 300 s por chamada; 2 GB de memória; pacote Python até
  500 MB; uma região só. A região padrão é Washington (`iad1`). São Paulo (`gru1`) existe, mas não
  confirmei se o Hobby permite escolhê-la.
- Hobby: a Vercel pausa o projeto que passar da cota mensal (até 30 dias).
- **Não confirmado:** se os termos restringem o Hobby a uso pessoal e não comercial. Conferir
  em vercel.com/legal/terms antes de o projeto receber financiamento.

## Decisão
**Entrada só com dados sintéticos.** Na demonstração, a pessoa escolhe um dos casos sintéticos do
golden set (`cv-*`) e uma vaga sintética. Não há envio de arquivo nem campo de texto livre. Assim
nenhum dado real chega à Vercel nem ao LLM, e o Gemini gratuito pode ser usado como manda o ADR-0007.
O limite de 4,5 MB deixa de importar.

**Servidor sem estado (resultado no navegador).**
- `POST /api/cv` devolve o resultado completo e uma assinatura HMAC dele (chave em variável de
  ambiente da Vercel).
- A decisão de manter ou tirar cada linha fica no navegador.
- O download recebe o resultado, a assinatura e os índices mantidos. O servidor confere a assinatura
  e gera o DOCX ou o TXT. Um resultado alterado no navegador é recusado: só linhas aprovadas pelo
  validador de fidelidade entram no arquivo (R2).
- "Apagar meus dados" limpa o estado do navegador. Não há nada a apagar no servidor.
- A fila de revisão em arquivo não existe na Vercel: na demonstração, a página da fila some e o
  aviso de revisão aparece no próprio resultado. Os itens da fila vão para o log, só com tarefa e
  motivo.

**Provedor e custo (R7).** Só o Gemini no plano gratuito (custo US$ 0). Nenhuma chave da Anthropic
na Vercel. A cota gratuita do Gemini é o teto. O acesso pede um código de demonstração (variável
de ambiente) para evitar uso por robôs. A estimativa de custo continua aparecendo antes de rodar.

**Python 3.12.** O projeto passa do 3.11 para o 3.12 inteiro (local, testes e Vercel), em vez de
manter duas versões. `verify.py` precisa ficar verde no 3.12.

**Segurança.**
- `TrustedHostMiddleware` com os hosts vindos de configuração (`127.0.0.1` e `localhost` no
  computador; o domínio da Vercel na demonstração).
- Continuam: cabeçalho `X-LinguaBit: 1` nas requisições que mudam estado, CSP e `no-store`.
- Nada do texto vai para logs (a Vercel guarda a saída do processo).
- Mesmo domínio para a interface e a API: sem CORS.

## Fora desta decisão
- Bot do Telegram e transcrição de áudio: continuam locais (ADR-0003).
- Pessoas reais na versão publicada: exigem outro ADR, com aviso de privacidade que cite a Vercel
  (operadora, fora do Brasil) e o Gemini; o checklist manual de acessibilidade; e um provedor que não
  use os textos para treino.

## Riscos aceitos
- A demonstração mostra só os casos sintéticos: não prova o comportamento com textos novos.
- Cota do Gemini gratuito esgotada (erro 429): a página explica e sugere tentar mais tarde.
- Pausa do projeto pela Vercel se a cota mensal acabar.

## Consequências
- Fase 5 (deploy de demonstração): servidor sem estado com assinatura, modo demonstração com casos
  sintéticos, código de acesso, hosts configuráveis, Python 3.12, configuração da Vercel e testes
  Playwright contra a URL publicada.
- A web local (`linguabit web`) continua aceitando arquivo e texto livre, só em `127.0.0.1`.
