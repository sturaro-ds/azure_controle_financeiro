"""Registra o menu de comandos do bot no Telegram (botão "Menu" ao lado do campo de texto).

O token é lido da variável de ambiente TELEGRAM_BOT_TOKEN; busque-o do Key Vault sem exibir:

    TELEGRAM_BOT_TOKEN=$(az keyvault secret show --vault-name <cofre> --name telegram-bot-token --query value -o tsv) \\
        uv run python scripts/registrar_comandos.py
"""
import os

import httpx

COMANDOS = [
    {"command": "resumo", "description": "Infográfico de resumo: planejado x realizado"},
    {"command": "planejar", "description": "Planejar o mês (ou copiar o anterior)"},
    {"command": "categorias", "description": "Ver, criar ou excluir categorias"},
    {"command": "manual", "description": "Manual de uso em carrossel"},
]

resp = httpx.post(f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/setMyCommands",
                  json={"commands": COMANDOS}, timeout=20)
print(resp.status_code, resp.json().get("ok"))
