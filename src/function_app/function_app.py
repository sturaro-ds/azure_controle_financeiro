"""Ponto de entrada da Azure Function (modelo de programação Python v2).

Rota: POST /api/telegram/webhook
- message        -> agente (texto e/ou foto) -> resposta + botões de confirmação
- callback_query -> Confirmar/Cancelar um lançamento pendente, direto no Cosmos (sem modelo, ADR-005)

Fase 2: se o tempo de resposta do agente incomodar, o webhook passa a só enfileirar
(Storage Queue) e outra Function processa. Por ora, processamento síncrono é mais simples.
"""
import hmac
import logging
from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

import azure.functions as func

from core.agent import Agente
from core.comandos import USO, interpretar_mes, resumo_visual
from core.config import get_settings
from core.models import Natureza, Status, Tipo, formatar_brl
from core.repository import Repositorio
from core.telegram import Telegram
from core.tools import Contexto

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)  # a proteção é o secret do Telegram


@lru_cache
def _repo() -> Repositorio:
    s = get_settings()
    return Repositorio(s.cosmos_endpoint, s.cosmos_database)


@lru_cache
def _telegram() -> Telegram:
    return Telegram(get_settings().telegram_bot_token)


@lru_cache
def _agente() -> Agente:
    return Agente(get_settings(), _repo())


@app.route(route="telegram/webhook", methods=["POST"])
def telegram_webhook(req: func.HttpRequest) -> func.HttpResponse:
    secret = req.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not hmac.compare_digest(secret, get_settings().telegram_webhook_secret):
        return func.HttpResponse(status_code=401)

    update = req.get_json()
    if not _repo().marcar_update_processado(update["update_id"]):
        return func.HttpResponse(status_code=200)  # reenvio: já processado

    try:
        if "callback_query" in update:
            _tratar_callback(update["callback_query"])
        elif "message" in update:
            _tratar_mensagem(update["message"])
    except Exception:
        # Respondemos 200 mesmo assim: um 5xx faria o Telegram reenviar em loop.
        logging.exception("falha ao processar update %s", update.get("update_id"))
    return func.HttpResponse(status_code=200)


def _tratar_mensagem(msg: dict) -> None:
    chat_id, telegram_id = msg["chat"]["id"], msg["from"]["id"]
    usuario = _repo().usuario_por_telegram(telegram_id)
    if usuario is None:
        _telegram().enviar(chat_id, f"Usuário não cadastrado. Seu id do Telegram é {telegram_id}.")
        return

    comando, _, argumento = (msg.get("text") or "").strip().partition(" ")
    if comando.split("@")[0] == "/resumo":  # "/resumo@nome_do_bot" também vale
        _tratar_resumo(chat_id, usuario, argumento)
        return

    texto = msg.get("text") or msg.get("caption")
    imagem =_telegram().baixar_arquivo(msg["photo"][-1]["file_id"]) if msg.get("photo") else None
    if not texto and not imagem:
        _telegram().enviar(chat_id, "Por enquanto entendo texto e foto.")
        return

    ctx = Contexto(usuario=usuario, repo=_repo())
    resposta = _agente().processar(ctx, texto, imagem)
    _telegram().enviar(chat_id, resposta)

    for lanc in ctx.pendentes:
        sinal = "-" if lanc.tipo == Tipo.DESPESA else "+"
        resumo = (
            f"{sinal}{formatar_brl(lanc.valor_centavos)} · {lanc.categoria} · "
            f"{'fixa' if lanc.natureza == Natureza.FIXA else 'variável'}\n"
            f"{lanc.descricao} · {lanc.data.strftime('%d/%m/%Y')}"
        )
        botoes = [[
            {"text": "Confirmar", "callback_data": f"ok:{lanc.id}"},
            {"text": "Cancelar", "callback_data": f"x:{lanc.id}"},
        ]]
        _telegram().enviar(chat_id, resumo, botoes)


def _tratar_resumo(chat_id: int, usuario, argumento: str) -> None:
    """/resumo [mês]: tratado só pelo código (sem modelo). O userId vem do cadastro, nunca do texto."""
    hoje = datetime.now(ZoneInfo(get_settings().timezone)).date()
    mes = interpretar_mes(argumento, hoje)
    if mes is None:
        _telegram().enviar(chat_id, USO)
        return
    png, legenda = resumo_visual(_repo(), usuario.userId, mes)
    if png is None:
        _telegram().enviar(chat_id, legenda)
    else:
        _telegram().enviar_foto(chat_id, png, legenda)


def _tratar_callback(cb: dict) -> None:
    usuario = _repo().usuario_por_telegram(cb["from"]["id"])
    acao, _, lanc_id = cb.get("data", "").partition(":")
    if usuario is None or acao not in ("ok", "x"):
        _telegram().responder_callback(cb["id"], "Ação inválida")
        return

    status = Status.CONFIRMADO if acao == "ok" else Status.CANCELADO
    # partition_key = userId de quem clicou: impossível confirmar lançamento de outra pessoa
    lanc = _repo().atualizar_status(usuario.userId, lanc_id, status)
    if lanc is None:
        _telegram().responder_callback(cb["id"], "Lançamento não encontrado")
        return

    _telegram().responder_callback(cb["id"], "Confirmado" if acao == "ok" else "Cancelado")
    marca = "✅" if acao == "ok" else "❌"
    msg = cb["message"]
    _telegram().editar(msg["chat"]["id"], msg["message_id"], f"{marca} {msg.get('text', '')}")
