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
from openai import BadRequestError

from .config import Settings
from .repository import Repositorio
from .tools import Contexto, executar_tool

MAX_ITERACOES = 5

# Quando o contexto enviado numa chamada passa disso, a conversa é encerrada ao fim da mensagem e a próxima
# começa limpa. Sem teto, o histórico crescia sem parar (45 mil tokens/chamada): lento, caro e estourava o
# limite de tokens por minuto do deployment (429). O saldo e os lançamentos vivem no Cosmos, não na conversa.
LIMITE_TOKENS_CONTEXTO = 12_000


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

    def _criar_resposta(self, ctx: Contexto, entrada: list[dict], primeira_chamada: bool):
        """responses.create; se a conversa guardada não existe mais ou travou, começa outra (só na 1ª chamada da mensagem).

        Acontece quando o conversation_id foi criado por outra identidade ou ficou inválido. Sem isso, o bot
        ficaria mudo para o usuário até alguém zerar o campo no Cosmos. Perde-se só o histórico da conversa.
        """
        try:
            return self._openai.responses.create(input=entrada, conversation=self._conversation_id(ctx))
        except BadRequestError as exc:
            msg = str(exc)
            inexistente = "not found" in msg and "onversation" in msg
            # Conversa travada: um function_call ficou sem resposta (ex.: 429 ao devolver o resultado da tool).
            travada = "No tool output found" in msg
            if not primeira_chamada or not (inexistente or travada):
                raise
            logging.warning("conversa %s %s; criando nova", ctx.usuario.conversation_id,
                            "inexistente" if inexistente else "travada em function_call sem resposta")
            ctx.usuario.conversation_id = None
            return self._openai.responses.create(input=entrada, conversation=self._conversation_id(ctx))

    def _encerrar_se_grande(self, ctx: Contexto, resp) -> None:
        """Zera a conversa guardada quando o contexto ficou grande. Só na resposta final: no meio do loop de
        tools, o function_call_output precisa continuar na mesma conversa."""
        tokens = getattr(getattr(resp, "usage", None), "input_tokens", None)
        if isinstance(tokens, int) and tokens > LIMITE_TOKENS_CONTEXTO and ctx.usuario.conversation_id:
            logging.info("contexto de %s tokens; próxima mensagem começa conversa nova", tokens)
            ctx.usuario.conversation_id = None
            self._repo.salvar_usuario(ctx.usuario)

    def processar(self, ctx: Contexto, texto: str | None, imagem: bytes | None = None) -> str:
        hoje = datetime.now(ZoneInfo(self._settings.timezone)).date().isoformat()
        conteudo: list[dict] = [{"type": "input_text", "text": f"[hoje: {hoje}] [usuário: {ctx.usuario.nome}] {texto or ''}".strip()}]
        if imagem:
            b64 = base64.b64encode(imagem).decode()
            conteudo.append({"type": "input_image", "image_url": f"data:image/jpeg;base64,{b64}"})

        entrada: list[dict] = [{"role": "user", "content": conteudo}]

        for iteracao in range(MAX_ITERACOES):
            resp = self._criar_resposta(ctx, entrada, primeira_chamada=iteracao == 0)
            chamadas = [item for item in resp.output if item.type == "function_call"]
            if not chamadas:
                self._encerrar_se_grande(ctx, resp)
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
