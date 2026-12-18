# ADR-0010: Respostas em áudio no bot (texto para fala)

- **Status:** aceita (pedido da pessoa responsável, 2026-12-18)
- **Data:** 2026-12-18
- **Complementa:** ADR-0001 (áudio transcrito localmente), ADR-0007 (Gemini no plano gratuito)

## Contexto
No teste com o bot real, a pessoa que estuda inglês conversou por áudio e pediu que a Suze
respondesse também em áudio: ouvir a pronúncia faz parte do aprendizado. O bot só respondia texto.

## Decisão
- **Quando:** só em resposta a um áudio, e só se a pessoa não desligou (`/voz` liga e desliga;
  começa ligado). Mensagens de texto recebem só texto.
- **O quê:** só a parte de conversa (a resposta e a pergunta, na língua estudada). A correção fica
  em texto, para a pessoa ler a explicação na língua materna. Respostas longas (mais de 600
  caracteres, cerca de 40 s) ficam só em texto.
- **Ordem:** o texto vai primeiro; o áudio vem depois. Se a voz falhar, a pessoa já tem a resposta
  e o bot só registra o motivo no log (sem texto).
- **Provedor agora: Gemini TTS no plano gratuito** (`gemini-3.8-flash-tts`, voz `Kore`, cerca de
  4 s por resposta). Usa a mesma chave e o mesmo aviso do ADR-0007.
- **Privacidade (R4):** antes de o texto sair do computador, todo dado pessoal que o agente
  mascarou é tirado de novo (o agente o devolveu para a resposta escrita), e o scrubber roda mais
  uma vez. Nomes, e-mails e telefones nunca chegam ao serviço de voz.
- **Custo (R7):** a estimativa é mostrada antes de cada chamada (US$ 0 no gratuito). Com
  `GEMINI_TIER=paid`, a voz fica desligada até o preço do TTS ser cadastrado em `pricing.py`.
- **Formato:** o WAV do Gemini vira OGG/Opus com PyAV (já instalado pelo extra `audio`) e vai pelo
  `sendVoice` do Telegram. `VOICE_REPLIES=off` desliga tudo.

## Alternativas
| Opção | Custo | Privacidade | Situação |
|---|---|---|---|
| Gemini TTS gratuito | sem custo; mesma cota do Gemini | texto (sem dados pessoais) vai ao Google, que pode usá-lo em treino | **escolhida agora** |
| ElevenLabs | pago (créditos por caractere) | texto vai à ElevenLabs; contrato pago sem uso para treino | **quando houver financiamento** |
| Piper (local) | sem custo | o texto não sai do computador | alternativa offline, se a cota do Gemini faltar |

## Caminho para escalar
1. **Com financiamento (ONGs, empresas, universidades):** trocar o Gemini TTS pelo ElevenLabs,
   com vozes mais naturais e sotaques variados, e um contrato que não use os textos para treino.
   A troca é uma nova classe que implementa `Speaker` (`speak` e `estimate`) em
   `src/linguabit/bot/voice.py`, escolhida por variável de ambiente; o resto do bot não muda.
   Antes: cadastrar o preço por caractere para a estimativa de custo (R7) e atualizar o aviso de
   privacidade.
2. **Mais pessoas usando:** a cota gratuita do Gemini passa a ser dividida entre texto e voz. O
   primeiro limite a aparecer será o da cota; nesse ponto, ou o plano pago, ou o Piper local para
   a voz.
3. **Pronúncia:** com ElevenLabs, dá para oferecer a frase corrigida em áudio lento ("repita comigo").

## Consequências
- Cada resposta a áudio passa a fazer até 3 chamadas ao Gemini (correção, conversa, voz).
- O aviso de privacidade do cadastro precisa citar a voz (pendente em `docs/TODO.md`, junto com o
  texto que ainda fala da Anthropic).
