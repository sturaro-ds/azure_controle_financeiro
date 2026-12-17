"""Ponto de entrada da Azure Function (modelo de programação Python v2).

Rota: POST /api/telegram/webhook
- message        -> agente (texto, foto e/ou voz transcrita) -> resposta + botões de confirmação
- callback_query -> Confirmar/Cancelar um lançamento pendente, direto no Cosmos (sem modelo, ADR-005)

Fase 2: se o tempo de resposta do agente incomodar, o webhook passa a só enfileirar
(Storage Queue) e outra Function processa. Por ora, processamento síncrono é mais simples.
"""
import hmac
import logging
import threading
from contextlib import contextmanager
from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

import azure.functions as func
import httpx

from core.agent import Agente
from core.avisos import tem_duplicidade, texto_cancelamento, texto_confirmacao
from core import categorias, manual, planejamento
from core.comandos import (PREFIXO_DETALHES, USO, botao_detalhes, detalhes_visuais, interpretar_mes, nome_do_mes,
                           nome_extenso, resumo_visual)
from core.config import get_settings
from core.models import Status
from core.repository import Repositorio
from core.telegram import Telegram, TelegramErro
from core.tools import Contexto
from core.transcricao import Transcritor

# O httpx registra a URL de cada chamada em INFO, e a do Telegram contém o token do bot. Sem isso, o token
# vai parar no Application Insights. O logger de HTTP do SDK do Azure só despeja cabeçalhos (ruído nos logs).
for _nome in ("httpx", "httpcore", "azure.core.pipeline.policies.http_logging_policy"):
    logging.getLogger(_nome).setLevel(logging.WARNING)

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


@lru_cache
def _transcritor() -> Transcritor:
    return Transcritor(get_settings().speech_endpoint)


# Limites da mensagem de voz: controlam custo e o tempo da Function (o processamento é síncrono).
VOZ_MAX_SEGUNDOS = 60
VOZ_MAX_BYTES = 2_000_000


def _texto_da_voz(chat_id: int, voz: dict) -> str | None:
    """Transcreve a mensagem de voz e mostra ao usuário o que foi entendido. None = já respondeu o motivo."""
    if not get_settings().speech_endpoint:
        _telegram().enviar(chat_id, "Por enquanto entendo texto e foto.")
        return None
    if voz.get("duration", 0) > VOZ_MAX_SEGUNDOS or voz.get("file_size", 0) > VOZ_MAX_BYTES:
        _telegram().enviar(chat_id, f"Áudio muito longo: manda de até {VOZ_MAX_SEGUNDOS} segundos, ou escreve.")
        return None
    texto = _transcritor().transcrever(_telegram().baixar_arquivo(voz["file_id"]))
    if not texto:
        _telegram().enviar(chat_id, "Não consegui entender o áudio. Pode repetir ou escrever?")
        return None
    _telegram().enviar(chat_id, f"🎙️ Entendi: \"{texto}\"")  # o usuário vê na hora se ouvimos errado
    return texto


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


@contextmanager
def _mostrando_digitando(chat_id: int):
    """Mantém "digitando…" aparecendo enquanto o agente trabalha (o Telegram apaga o aviso a cada ~5 s).

    Só melhora a percepção de espera: qualquer falha aqui é ignorada e nunca derruba o atendimento.
    """
    parar = threading.Event()

    def _loop():
        while not parar.is_set():
            try:
                _telegram().digitando(chat_id)
            except Exception:
                logging.debug("não consegui enviar 'digitando'", exc_info=True)
            parar.wait(4)

    fio = threading.Thread(target=_loop, daemon=True)
    fio.start()
    try:
        yield
    finally:
        parar.set()


def _tratar_mensagem(msg: dict) -> None:
    chat_id, telegram_id = msg["chat"]["id"], msg["from"]["id"]
    usuario = _repo().usuario_por_telegram(telegram_id)
    if usuario is None:
        _telegram().enviar(chat_id, f"Usuário não cadastrado. Seu id do Telegram é {telegram_id}.")
        return

    comando, _, argumento = (msg.get("text") or "").strip().partition(" ")
    nome_do_comando = comando.split("@")[0]  # "/resumo@nome_do_bot" também vale
    if nome_do_comando == "/resumo":
        _tratar_resumo(chat_id, usuario, argumento)
        return
    if nome_do_comando == "/planejar":
        _tratar_planejar(chat_id, usuario, argumento)
        return
    if nome_do_comando == "/categorias":
        _telegram().enviar(chat_id, categorias.texto_lista(usuario.categorias))
        return
    if nome_do_comando == "/start":
        _telegram().enviar(chat_id, manual.boas_vindas(usuario.nome), manual.botoes_boas_vindas())
        return
    if nome_do_comando in ("/manual", "/ajuda"):
        _telegram().enviar_foto(chat_id, manual.ler_slide(0), botoes=manual.botoes(0))
        return

    texto = msg.get("text") or msg.get("caption")
    voz = msg.get("voice") or msg.get("audio")
    if voz and not texto:
        texto = _texto_da_voz(chat_id, voz)
        if texto is None:
            return
    imagem =_telegram().baixar_arquivo(msg["photo"][-1]["file_id"]) if msg.get("photo") else None
    if not texto and not imagem:
        _telegram().enviar(chat_id, "Por enquanto entendo texto e foto.")
        return

    ctx = Contexto(usuario=usuario, repo=_repo(), hoje=datetime.now(ZoneInfo(get_settings().timezone)).date())
    with _mostrando_digitando(chat_id):
        resposta = _agente().processar(ctx, texto, imagem)
    _telegram().enviar(chat_id, resposta)

    for lanc in ctx.pendentes:
        avisos = ctx.avisos.get(lanc.id, [])
        resumo = texto_confirmacao(lanc, avisos)
        botoes = [[
            {"text": "⚠️ Confirmar" if tem_duplicidade(avisos) else "Confirmar", "callback_data": f"ok:{lanc.id}"},
            {"text": "Cancelar", "callback_data": f"x:{lanc.id}"},
        ]]
        _telegram().enviar(chat_id, resumo, botoes)

    for nome in ctx.a_remover:
        botoes = [[
            {"text": "Excluir categoria", "callback_data": f"rc:{categorias.chave(nome)}"},
            {"text": "Manter", "callback_data": f"kc:{categorias.chave(nome)}"},
        ]]
        _telegram().enviar(chat_id, f"Excluir a categoria {nome}?\nLançamentos antigos continuam com esse nome; "
                                    "só não dá mais para lançar nela.", botoes)

    for lanc in ctx.a_cancelar:
        botoes = [[
            {"text": "Cancelar lançamento", "callback_data": f"del:{lanc.id}"},
            {"text": "Manter", "callback_data": f"keep:{lanc.id}"},
        ]]
        _telegram().enviar(chat_id, texto_cancelamento(lanc), botoes)


def _tratar_resumo(chat_id: int, usuario, argumento: str) -> None:
    """/resumo [mês]: tratado só pelo código (sem modelo). O userId vem do cadastro, nunca do texto."""
    hoje = datetime.now(ZoneInfo(get_settings().timezone)).date()
    mes = interpretar_mes(argumento, hoje)
    if mes is None:
        _telegram().enviar(chat_id, USO)
        return
    png, legenda = resumo_visual(_repo(), usuario.userId, mes, usuario.nome, hoje)
    if png is None:
        _telegram().enviar(chat_id, legenda)
    else:
        _telegram().enviar_foto(chat_id, png, legenda, botoes=botao_detalhes(mes))


def _tratar_detalhes_callback(cb: dict, usuario, mes: str) -> None:
    """Botão "Ver detalhes" do /resumo: manda as imagens com todas as categorias do mês (sem modelo)."""
    hoje = datetime.now(ZoneInfo(get_settings().timezone)).date()
    if interpretar_mes(mes, hoje) != mes:
        _telegram().responder_callback(cb["id"], "Ação inválida")
        return
    chat_id = cb["message"]["chat"]["id"]
    imagens = detalhes_visuais(_repo(), usuario.userId, mes, usuario.nome)
    _telegram().responder_callback(cb["id"], None if imagens else "Nada para detalhar")
    for i, png in enumerate(imagens):
        _telegram().enviar_foto(chat_id, png, f"Detalhes de {nome_do_mes(mes)}" if i == 0 else None)


def _tratar_planejar(chat_id: int, usuario, argumento: str) -> None:
    """/planejar [mês]: mostra o plano do mês anterior com botões para copiar. Sem modelo."""
    hoje = datetime.now(ZoneInfo(get_settings().timezone)).date()
    destino = interpretar_mes(argumento, hoje)
    if destino is None:
        _telegram().enviar(chat_id, USO.replace("/resumo", "/planejar"))
        return
    atual = _repo().orcamentos_do_mes(usuario.userId, destino)
    if atual:
        texto = planejamento.texto_do_plano(atual, f"Planejamento de {nome_extenso(destino)}")
        _telegram().enviar(chat_id, texto + "\n\nPara ajustar, escreva por exemplo: mercado variável 1300")
        return
    origem = planejamento.mes_anterior(destino)
    anterior = _repo().orcamentos_do_mes(usuario.userId, origem)
    if not anterior:
        _telegram().enviar(chat_id, f"Ainda não há planejamento em {nome_extenso(destino)} nem em {nome_extenso(origem)}.\n\n"
                                    + planejamento.COMO_PLANEJAR)
        return
    texto = planejamento.texto_do_plano(anterior, f"{nome_extenso(destino)} ainda não tem planejamento. Em {nome_extenso(origem)}:")
    _telegram().enviar(chat_id, texto + "\n\nO que você quer fazer?", planejamento.botoes(destino))


def _tratar_planejamento_callback(cb: dict, usuario, data: str) -> None:
    _, modo, destino = data.split(":", 2)
    hoje = datetime.now(ZoneInfo(get_settings().timezone)).date()
    if modo not in planejamento.MODOS or interpretar_mes(destino, hoje) != destino:
        _telegram().responder_callback(cb["id"], "Ação inválida")
        return
    origem = planejamento.mes_anterior(destino)
    msg = cb["message"]
    if modo == "z":
        _telegram().editar(msg["chat"]["id"], msg["message_id"],
                           f"Plano de {nome_extenso(destino)} em branco.\n\n" + planejamento.COMO_PLANEJAR)
        _telegram().responder_callback(cb["id"], "Começando do zero")
        return
    n = planejamento.copiar_plano(_repo(), usuario.userId, origem, destino, apenas_fixas=modo == "f")
    plano = planejamento.texto_do_plano(_repo().orcamentos_do_mes(usuario.userId, destino), f"Planejamento de {nome_extenso(destino)}")
    cabecalho = (f"Copiei {n} linha(s) de {nome_do_mes(origem)} para {nome_do_mes(destino)}."
                 if n else "Nada novo para copiar: esses valores já estavam no mês.")
    _telegram().editar(msg["chat"]["id"], msg["message_id"],
                       f"{cabecalho}\n\n{plano}\n\nPara ajustar, escreva por exemplo: mercado variável 1300")
    _telegram().responder_callback(cb["id"], "Copiado" if n else "Nada a copiar")


def _tratar_manual_callback(cb: dict, data: str) -> None:
    indice = manual.indice_do_callback(data)
    if indice is None:
        _telegram().responder_callback(cb["id"], "Ação inválida")
        return
    msg = cb["message"]
    if "photo" not in msg:  # veio da boas-vindas (texto): não dá para trocar a foto, então envia o slide
        _telegram().enviar_foto(msg["chat"]["id"], manual.ler_slide(indice), botoes=manual.botoes(indice))
        _telegram().responder_callback(cb["id"])
        return
    try:
        _telegram().trocar_foto(msg["chat"]["id"], msg["message_id"], manual.ler_slide(indice), manual.botoes(indice))
    except TelegramErro:
        pass  # tocar no mesmo slide: o Telegram recusa edição sem mudança ("message is not modified")
    _telegram().responder_callback(cb["id"])


def _tratar_callback(cb: dict) -> None:
    usuario = _repo().usuario_por_telegram(cb["from"]["id"])
    if usuario is not None and cb.get("data", "").startswith(f"{manual.PREFIXO_CALLBACK}:"):
        _tratar_manual_callback(cb, cb["data"])
        return
    if usuario is not None and cb.get("data", "").startswith(f"{planejamento.PREFIXO_CALLBACK}:"):
        _tratar_planejamento_callback(cb, usuario, cb["data"])
        return
    acao, _, lanc_id = cb.get("data", "").partition(":")
    if usuario is not None and acao == PREFIXO_DETALHES:
        _tratar_detalhes_callback(cb, usuario, lanc_id)
        return
    if usuario is not None and acao in ("rc", "kc"):
        _tratar_categoria_callback(cb, usuario, acao, lanc_id)
        return
    if usuario is None or acao not in ("ok", "x", "del", "keep"):
        _telegram().responder_callback(cb["id"], "Ação inválida")
        return
    if acao in ("del", "keep"):
        _tratar_cancelamento_callback(cb, usuario, acao, lanc_id)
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


def _tratar_categoria_callback(cb: dict, usuario, acao: str, valor: str) -> None:
    """Botões do cartão de exclusão de categoria. A categoria é achada na lista do próprio usuário pela chave."""
    msg = cb["message"]
    nome = categorias.achar_por_chave(usuario.categorias, valor)
    if nome is None or nome == categorias.PROTEGIDA:
        _telegram().responder_callback(cb["id"], "Categoria não encontrada")
        return
    if acao == "kc":
        _telegram().responder_callback(cb["id"], "Mantida")
        _telegram().editar(msg["chat"]["id"], msg["message_id"], f"↩️ Categoria {nome} mantida")
        return
    usuario.categorias.remove(nome)
    _repo().salvar_usuario(usuario)
    _telegram().responder_callback(cb["id"], "Excluída")
    _telegram().editar(msg["chat"]["id"], msg["message_id"], f"🗑️ Categoria {nome} excluída")


def _tratar_cancelamento_callback(cb: dict, usuario, acao: str, lanc_id: str) -> None:
    """Botões do cartão de cancelamento: vale para lançamento confirmado ou pendente do próprio usuário (partition_key)."""
    msg = cb["message"]
    corpo = msg.get("text", "").removeprefix("Cancelar este lançamento?\n")
    if acao == "keep":
        _telegram().responder_callback(cb["id"], "Mantido")
        _telegram().editar(msg["chat"]["id"], msg["message_id"], f"↩️ Mantido\n{corpo}")
        return
    lanc = _repo().obter_lancamento(usuario.userId, lanc_id)
    if lanc is None or lanc.status not in (Status.CONFIRMADO, Status.PENDENTE):
        _telegram().responder_callback(cb["id"], "Lançamento indisponível")
        return
    _repo().atualizar_status(usuario.userId, lanc_id, Status.CANCELADO)
    _telegram().responder_callback(cb["id"], "Cancelado")
    _telegram().editar(msg["chat"]["id"], msg["message_id"], f"🗑️ Cancelado\n{corpo}")


@app.timer_trigger(schedule="0 0 11 1 * *", arg_name="timer", run_on_startup=False)  # dia 1, 11:00 UTC = 08:00 em Brasília
def lembrete_mensal(timer: func.TimerRequest) -> None:
    """Todo dia 1: convida cada usuário a planejar o mês novo (o bot só escreve para quem já falou com ele)."""
    hoje = datetime.now(ZoneInfo(get_settings().timezone)).date()
    mes = hoje.strftime("%Y-%m")
    for usuario in _repo().listar_usuarios():
        try:
            _telegram().enviar(
                usuario.telegram_id,
                f"Começou {nome_extenso(mes)}! Que tal planejar o mês? Toque em /planejar: mostro o planejamento do mês "
                "passado e você copia o que quiser.",
            )
        except Exception:
            logging.exception("falha ao enviar o lembrete mensal para %s", usuario.userId)
