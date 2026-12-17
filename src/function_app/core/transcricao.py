"""Transcrição de áudio (mensagem de voz do Telegram -> texto) com um deployment do Foundry.

O texto transcrito segue o mesmo caminho de uma mensagem digitada; nada aqui mexe no agente.
"""
from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

# Mensagens de voz do Telegram são OGG/Opus; a API de transcrição aceita o formato direto.
NOME_ARQUIVO = "voz.ogg"
TIPO_ARQUIVO = "audio/ogg"


class Transcritor:
    def __init__(self, project_endpoint: str, deployment: str):
        self._deployment = deployment
        project = AIProjectClient(endpoint=project_endpoint, credential=DefaultAzureCredential())
        self._openai = project.get_openai_client()  # sem agent_name: é chamada de modelo, não do agente

    def transcrever(self, audio: bytes) -> str:
        resp = self._openai.audio.transcriptions.create(
            model=self._deployment,
            file=(NOME_ARQUIVO, audio, TIPO_ARQUIVO),
            language="pt",
        )
        return (resp.text or "").strip()
