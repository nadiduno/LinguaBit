# ADR-0011: Bot do Telegram em um servidor gratuito na nuvem

- **Status:** aceita (pessoa responsável, 2026-12-29), só para a fase de teste
- **Data:** 2026-12-29
- **Altera:** ADR-0003 (o bot e os dados saem do computador da pessoa responsável)

## Contexto
A demonstração web já está na Vercel (ADR-0008). O bot só responde com o computador ligado. Ele
precisa de um processo contínuo (long polling), de disco para `data/` e de memória para transcrever
o áudio, por isso não cabe na Vercel nem em planos gratuitos que dormem.

## Decisão
- VM **Oracle Cloud Always Free**, Ubuntu 24.04 ARM, região São Paulo, 2 OCPUs e 4 GB de RAM.
- Fase de teste: só a pessoa responsável e convites que ela escolher. Abrir para o público
  continua dependendo da revisão do ADR-0003.
- Mesmo código e mesma transcrição com faster-whisper; o áudio não vai a nenhuma API de IA.
- Dados em `/var/lib/linguabit`, com permissão só para o usuário do serviço. O `.env` fica no
  servidor com permissão 0600.
- Só a porta do SSH fica aberta, com chave. O bot só faz conexões de saída.
- Começa sem copiar o `data/` do computador: cada pessoa entra com um convite novo e aceita o aviso
  novo, que diz que o LinguaBit funciona em um servidor alugado.
- Atualização manual (rodar `setup.sh` de novo), por decisão de uma pessoa.

## Alternativas (consultadas em 2026-12-29)
| Opção | Situação |
|---|---|
| Google Cloud `e2-micro` | Gratuita, mas só nos EUA e pequena demais para o modelo `small` |
| Render e similares gratuitos | Dormem sem tráfego de entrada; o long polling para |
| Computador local (ADR-0003) | Continua funcionando; é o plano B |

## LGPD e riscos
- A Oracle passa a ser operadora (hospedagem). Com a região São Paulo, a VM e o disco ficam no Brasil;
  o envio ao Gemini e ao Telegram não muda.
- A Oracle pode recuperar VMs ociosas: em 7 dias, CPU (percentil 95), rede **e** memória abaixo de
  20%. Com 4 GB em vez de 12 GB, a proporção de memória usada é maior, o que reduz o risco, mas não o
  elimina. Perder a VM significa refazer a instalação e os convites; não há backup nesta fase.
- Pode faltar capacidade gratuita na região ("out of host capacity"), e os limites podem mudar.
- Só um bot pode usar o token por vez: desligar o do computador antes de ligar o do servidor.
