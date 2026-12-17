"""Transcrição de áudio (mensagem de voz do Telegram -> texto) com a Fast Transcription do Azure Speech.

Usa o próprio recurso do Foundry (kind AIServices já inclui o Speech); a identidade da Function entra pelo papel
"Foundry User" (Microsoft.CognitiveServices/*), sem chave. O texto transcrito segue o mesmo caminho de uma
mensagem digitada; nada aqui mexe no agente.
Referência: https://learn.microsoft.com/azure/ai-services/speech-service/fast-transcription-create
"""
import json

import httpx
from azure.identity import DefaultAzureCredential

ESCOPO = "https://cognitiveservices.azure.com/.default"
API_VERSION = "2025-10-15"


class Transcritor:
    def __init__(self, speech_endpoint: str, locale: str = "pt-BR"):
        # Ex.: https://proj-foundry-04.cognitiveservices.azure.com (precisa do subdomínio próprio do recurso)
        self._url = f"{speech_endpoint.rstrip('/')}/speechtotext/transcriptions:transcribe"
        self._locale = locale
        self._credencial = DefaultAzureCredential()

    def transcrever(self, audio: bytes) -> str:
        token = self._credencial.get_token(ESCOPO).token
        resp = httpx.post(
            self._url,
            params={"api-version": API_VERSION},
            headers={"Authorization": f"Bearer {token}"},
            # O Telegram manda OGG/Opus, formato aceito direto; a API reconhece pelo conteúdo.
            files={"audio": ("voz.ogg", audio, "audio/ogg"),
                   "definition": (None, json.dumps({"locales": [self._locale]}), "application/json")},
            timeout=30,
        )
        resp.raise_for_status()
        frases = resp.json().get("combinedPhrases") or []
        return " ".join(f.get("text", "") for f in frases).strip()
