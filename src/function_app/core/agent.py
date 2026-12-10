"""Conversa com o agente do Foundry e loop de function calling.

Fluxo (Responses API):
1. responses.create(input=mensagem, conversation=id) -> o modelo responde com texto OU com function_calls
2. Executamos cada function_call e devolvemos function_call_output na mesma conversa
3. Repetimos até não haver mais function_calls (limite de iterações como proteção)

Referência: https://learn.microsoft.com/azure/foundry/agents/how-to/tools/function-calling
"""
import base64
import json
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

from .config import Settings
from .repository import Repositorio
from .tools import Contexto, executar_tool

MAX_ITERACOES = 5


class Agente:
    def __init__(self, settings: Settings, repo: Repositorio):
        self._settings = settings
        self._repo = repo
        self._project = AIProjectClient(
            endpoint=settings.foundry_project_endpoint, credential=DefaultAzureCredential()
        )
        # Cliente OpenAI já vinculado ao agente: responses.create usa instruções e tools dele.
        self._openai = self._project.get_openai_client(agent_name=settings.agent_name)

    def _conversation_id(self, ctx: Contexto) -> str:
        if not ctx.usuario.conversation_id:
            ctx.usuario.conversation_id = self._openai.conversations.create().id
            self._repo.salvar_usuario(ctx.usuario)
        return ctx.usuario.conversation_id

    def processar(self, ctx: Contexto, texto: str | None, imagem: bytes | None = None) -> str:
        hoje = datetime.now(ZoneInfo(self._settings.timezone)).date().isoformat()
        conteudo: list[dict] = [{"type": "input_text", "text": f"[hoje: {hoje}] {texto or ''}".strip()}]
        if imagem:
            b64 = base64.b64encode(imagem).decode()
            conteudo.append({"type": "input_image", "image_url": f"data:image/jpeg;base64,{b64}"})

        conversa = self._conversation_id(ctx)
        entrada: list[dict] = [{"role": "user", "content": conteudo}]

        for _ in range(MAX_ITERACOES):
            resp = self._openai.responses.create(input=entrada, conversation=conversa)
            chamadas = [item for item in resp.output if item.type == "function_call"]
            if not chamadas:
                return resp.output_text
            entrada = []
            for chamada in chamadas:
                resultado = executar_tool(chamada.name, chamada.arguments, ctx)
                logging.info("tool=%s resultado=%s", chamada.name, resultado.get("status") or resultado.get("erro"))
                entrada.append(
                    {
                        "type": "function_call_output",
                        "call_id": chamada.call_id,
                        "output": json.dumps(resultado, ensure_ascii=False, default=str),
                    }
                )
        return "Não consegui concluir agora. Pode reformular?"
