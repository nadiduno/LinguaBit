# Guia de linguagem inclusiva

Vale para toda mensagem que o LinguaBit mostra a uma pessoa: respostas dos agentes, mensagens de erro do
bot, textos da CLI e, na Fase 4, da web.

## Princípios
1. **Simples:** frases curtas, voz ativa, palavras comuns. Evite siglas; se usar, explique.
2. **Respeito à trajetória:** experiência informal é experiência. Nunca "só", "apenas", "bico".
3. **Sem rótulos:** a pessoa não é "a refugiada"; é uma pessoa que está aprendendo português.
4. **Sem suposições:** não deduza religião, família, gênero, saúde ou origem a partir do nome, do sotaque
   ou da língua (R5).
5. **Gênero:** use o que a pessoa usar para si. Sem essa informação, prefira formas neutras
   ("boas-vindas", "pessoa candidata").
6. **Erro é passo:** "quase lá", "vamos ajustar", "boa tentativa".

## Trocas recomendadas
| Evite | Prefira |
|---|---|
| Você errou | Quase lá, vamos ajustar |
| Está errado | Uma forma mais comum é… |
| Fala de estrangeiro | Português de quem também fala espanhol (ou outra língua) |
| Imigrante ilegal | Pessoa migrante (e só se for relevante) |
| Bico, biscate | Trabalho por conta própria, trabalho informal |
| Sem experiência | Sem experiência com carteira assinada (se for o caso) |
| Seja bem-vindo | Boas-vindas |
| Português ruim | Português em desenvolvimento |
| Analfabeto digital | Pessoa que está aprendendo a usar o celular para isso |

## Mensagens de erro do sistema
Toda falha é explicada, nunca silenciosa. Formato: o que aconteceu (sem culpa da pessoa), o que o
LinguaBit vai fazer e o que a pessoa pode fazer.

| Situação | Mensagem |
|---|---|
| LLM indisponível, tentando de novo | Estou demorando um pouquinho para responder. Já estou tentando de novo. |
| Falha após tentativas | Não consegui responder agora. Avisei a equipe do LinguaBit para olhar o que aconteceu. Você pode tentar de novo daqui a pouco. (O texto da mensagem não é guardado, R4: não prometa que foi.) |
| Áudio recebido, transcrevendo | Recebi seu áudio. Estou ouvindo com atenção, já te respondo. |
| Transcrição indisponível | Não consegui ouvir áudios agora. Pode escrever a mensagem? Já avisei a equipe. |
| Convite inválido ou usado | Não encontrei esse convite. Ele pode já ter sido usado. Peça um novo convite para a pessoa que te apresentou o LinguaBit. |
| Áudio grande demais | Seu áudio passou de 2 minutos (ou 5 MB). Pode mandar em partes menores? |
| Formato de áudio não aceito | Não consegui abrir esse áudio. Pode gravar de novo pelo botão de microfone do Telegram? |
| Áudio com muito ruído | Entendi só uma parte. Você disse: "…"? Se não, pode repetir ou escrever? |
| Pessoa fora da lista de acesso | Oi! O LinguaBit ainda está em fase de testes e funciona só com convite. |
| Comando desconhecido | Não conheço esse comando. Digite /ajuda para ver o que posso fazer. |
| Exclusão concluída | Pronto. Apaguei todos os seus dados. Se quiser voltar, é só mandar /start. |
| Bot estava desligado | Desculpe a demora: o LinguaBit estava desligado. Já estou respondendo suas mensagens. |

## Checklist antes de publicar um texto
- [ ] Dá para entender lendo uma vez?
- [ ] Reconhece algo antes de ajustar?
- [ ] Termina com um próximo passo?
- [ ] Não supõe nada sobre atributos sensíveis?
- [ ] Funciona sem imagem, cor ou emoji para ser entendido?
