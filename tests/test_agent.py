"""Recuperação do agente quando a conversa guardada não existe mais (sem Azure)."""
from types import SimpleNamespace

import httpx
import pytest
from openai import BadRequestError

from core.agent import Agente
from core.config import Settings
from core.models import Usuario
from core.tools import Contexto


def _erro_400(msg: str) -> BadRequestError:
    req = httpx.Request("POST", "https://exemplo")
    return BadRequestError(msg, response=httpx.Response(400, request=req), body=None)


class RepoFake:
    def __init__(self):
        self.salvos = []

    def salvar_usuario(self, u):
        self.salvos.append(u.conversation_id)


class OpenAIFake:
    def __init__(self, erro: Exception | None):
        self.erro, self.chamadas, self.criadas = erro, [], 0
        self.conversations = SimpleNamespace(create=self._criar)
        self.responses = SimpleNamespace(create=self._responder)

    def _criar(self):
        self.criadas += 1
        return SimpleNamespace(id=f"nova{self.criadas}")

    def _responder(self, input, conversation):
        self.chamadas.append(conversation)
        if self.erro and conversation == "velha":
            raise self.erro
        return SimpleNamespace(output=[], output_text="ok")


def _agente(openai_fake):
    a = Agente.__new__(Agente)
    a._settings = Settings("", "", "", "agente", "", "orcamento", "America/Sao_Paulo")
    a._repo, a._openai = RepoFake(), openai_fake
    return a


def _ctx(a):
    u = Usuario(id="a", userId="a", nome="A", telegram_id=1, categorias=["Mercado"], conversation_id="velha")
    return Contexto(usuario=u, repo=a._repo)


def test_conversa_inexistente_cria_nova_e_responde():
    fake = OpenAIFake(_erro_400("Conversation with id 'velha' not found."))
    a = _agente(fake)
    ctx = _ctx(a)
    assert a.processar(ctx, "oi") == "ok"
    assert fake.chamadas == ["velha", "nova1"] and ctx.usuario.conversation_id == "nova1"
    assert a._repo.salvos == ["nova1"]  # a nova conversa foi gravada


def test_outro_erro_400_nao_e_engolido():
    a = _agente(OpenAIFake(_erro_400("Invalid schema for function")))
    with pytest.raises(BadRequestError):
        a.processar(_ctx(a), "oi")


def _resp(tokens):
    return SimpleNamespace(output=[], output_text="ok", usage=SimpleNamespace(input_tokens=tokens))


def test_contexto_grande_zera_a_conversa_para_a_proxima_mensagem():
    from core.agent import LIMITE_TOKENS_CONTEXTO
    a = _agente(OpenAIFake(None))
    ctx = _ctx(a)
    a._encerrar_se_grande(ctx, _resp(LIMITE_TOKENS_CONTEXTO + 1))
    assert ctx.usuario.conversation_id is None and a._repo.salvos == [None]


def test_contexto_pequeno_mantem_a_conversa():
    a = _agente(OpenAIFake(None))
    ctx = _ctx(a)
    a._encerrar_se_grande(ctx, _resp(3000))
    assert ctx.usuario.conversation_id == "velha" and a._repo.salvos == []


def test_conversa_travada_em_function_call_cria_nova_e_responde():
    fake = OpenAIFake(_erro_400("No tool output found for function call call_abc."))
    a = _agente(fake)
    ctx = _ctx(a)
    assert a.processar(ctx, "oi") == "ok"
    assert fake.chamadas == ["velha", "nova1"] and ctx.usuario.conversation_id == "nova1"


def test_erro_do_telegram_nao_leva_a_url_com_o_token():
    import httpx
    from core.telegram import Telegram, TelegramErro
    token = "123456:SEGREDO"

    def resposta(request):
        return httpx.Response(401, json={"ok": False, "description": "Unauthorized"}, request=request)

    tg = Telegram(token)
    tg._http = httpx.Client(base_url=f"https://api.telegram.org/bot{token}", transport=httpx.MockTransport(resposta))
    with pytest.raises(TelegramErro) as exc:
        tg.enviar(1, "oi")
    assert "SEGREDO" not in str(exc.value) and "SEGREDO" not in repr(exc.value) and "401" in str(exc.value)
    assert exc.value.__cause__ is None and exc.value.__suppress_context__
