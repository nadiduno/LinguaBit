# ADR-0007: Gemini no plano gratuito

- **Status:** aceita
- **Data:** 2026-12-17
- **Substitui:** a regra "só plano pago" do ADR-0006. O resto do ADR-0006 continua valendo.
- **Altera:** R4 e R7 em `AGENTS.md` (ver R8)

## Contexto
Em 2026-12-17 a pessoa responsável decidiu usar o Gemini API no **plano gratuito**, sem custo. O
Gemini continua sendo a última alternativa: Haiku → Sonnet → Ollama → Gemini → fila de revisão.

**Uso por enquanto: só para teste**, com os casos sintéticos do golden set. O projeto vai buscar
financiamento de ONGs, empresas e universidades para escalar o produto. Com esse apoio, a ideia é
passar a provedores pagos que não usem os textos para treinar modelos e proteger melhor os dados
das pessoas usuárias.

Termos do Gemini API (consultados em 2026-12-16) para o plano gratuito:
- o Google usa o conteúdo enviado e as respostas para melhorar produtos e modelos;
- pessoas revisoras podem ler, anotar e processar entradas e saídas;
- os termos pedem para não enviar dados pessoais, sensíveis ou confidenciais.

## Decisão
- `GEMINI_TIER=free` é o padrão. O Gemini entra na cadeia sempre que houver `GEMINI_API_KEY`.
- Custo registrado como US$ 0 no plano gratuito. Com `GEMINI_TIER=paid`, vale a tabela do ADR-0006.
- Proteções que continuam obrigatórias antes de qualquer envio: scrubber de PII (nome, documentos,
  contatos, endereço, nascimento), mascaramento de atributos sensíveis (R5), sanitizador de
  injeção e, no currículo, separação dos dados pessoais antes da análise.
- Quem administra vê um aviso **a cada início** enquanto o plano gratuito estiver ativo.

## Riscos aceitos
- O texto que sai (já sem dados pessoais) ainda é a história de vida de uma pessoa migrante,
  refugiada, ribeirinha ou quilombola, e pode ser lido por pessoas no Google e usado em treino.
- O scrubber é por padrões: um nome solto no meio do texto, sem "meu nome é", pode passar.
- Limites de uso do plano gratuito: quando acabam (erro 429), a mensagem vai para a fila de revisão.

## Consequências
- Enquanto não houver financiamento, o Gemini gratuito serve para testar a cadeia de provedores
  com dados sintéticos. Rever este ADR quando houver apoio financeiro (plano pago) ou antes de abrir
  para usuárias reais, o que vier primeiro.
- **Se for usado com usuárias reais (Fase 3 em diante):** o aviso de privacidade e o consentimento do `/start` precisam
  dizer, em pt-BR simples, que mensagens sem dados pessoais podem ser processadas pelo Google e lidas
  por pessoas revisoras quando o sistema usa essa alternativa (LGPD, consentimento específico).
- Rever esta decisão se o projeto abrir para mais pessoas ou passar a ter orçamento.
