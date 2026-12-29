# Bot do Telegram na nuvem (Oracle Always Free)

Decisão e riscos: [ADR-0011](../specs/adr/0011-bot-cloud-hosting.md).

## 1. Conta e servidor (uma vez)
1. Crie a conta em <https://www.oracle.com/cloud/free/>. A Oracle pede um cartão para verificação.
   Em **Home Region**, escolha **Brazil East (São Paulo)**: não dá para mudar depois.
2. *Compute → Instances → Create instance*:
   - imagem **Canonical Ubuntu 24.04**;
   - shape **Ampere, VM.Standard.A1.Flex**, com **2 OCPUs e 4 GB**, com o selo *Always Free-eligible*;
   - rede: crie uma VCN com sub-rede pública e IPv4 público;
   - SSH: **Generate a key pair** e baixe a chave privada.
3. Se aparecer "out of host capacity", tente de novo mais tarde.
4. Anote o IP público. Não abra nenhuma porta além da 22 (SSH), que já vem aberta.

## 2. Instalar
Antes, desligue o bot do computador (Ctrl+C): dois bots com o mesmo token entram em conflito.
No PowerShell, na pasta do projeto, troque `CHAVE` pelo caminho da chave e `IP` pelo endereço:

```powershell
scp -i CHAVE .env ubuntu@IP:linguabit.env
scp -i CHAVE deploy/setup.sh ubuntu@IP:setup.sh
ssh -i CHAVE ubuntu@IP "chmod 600 linguabit.env; sudo bash setup.sh"
ssh -i CHAVE ubuntu@IP "sudo linguabit-admin invite"
```

O `.env` precisa de `LLM_PROVIDER=gemini`: não há Ollama no servidor. No Telegram, mande
`/start CÓDIGO` com o convite novo.

## 3. Dia a dia (no servidor)
```bash
sudo bash setup.sh                       # atualizar para a main
sudo systemctl status linguabit-bot      # está ligado?
sudo journalctl -u linguabit-bot -n 50   # log, sem texto das mensagens
sudo linguabit-admin costs               # custos estimados
sudo systemctl disable --now linguabit-bot   # desligar (antes de voltar ao computador)
```
