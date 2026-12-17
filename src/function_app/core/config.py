"""Configuração lida de variáveis de ambiente.

Local: vêm de local.settings.json. No Azure: das app settings da Function
(segredos via referência ao Key Vault).
"""
import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    telegram_webhook_secret: str
    foundry_project_endpoint: str
    agent_name: str
    cosmos_endpoint: str
    cosmos_database: str
    timezone: str
    transcribe_deployment: str = ""  # vazio = voz desligada; o bot segue entendendo texto e foto


@lru_cache
def get_settings() -> Settings:
    return Settings(
        telegram_bot_token=os.environ["TELEGRAM_BOT_TOKEN"],
        telegram_webhook_secret=os.environ["TELEGRAM_WEBHOOK_SECRET"],
        foundry_project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
        agent_name=os.environ.get("FOUNDRY_AGENT_NAME", "agente-orcamento"),
        cosmos_endpoint=os.environ["COSMOS_ENDPOINT"],
        cosmos_database=os.environ.get("COSMOS_DATABASE", "orcamento"),
        timezone=os.environ.get("TIMEZONE", "America/Sao_Paulo"),
        transcribe_deployment=os.environ.get("TRANSCRIBE_DEPLOYMENT", ""),
    )
