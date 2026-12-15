"""Cliente mínimo da Telegram Bot API (https://core.telegram.org/bots/api)."""
import json

import httpx

BASE = "https://api.telegram.org"


class TelegramErro(Exception):
    """Falha da Bot API. Não herda de httpx.HTTPStatusError de propósito: a mensagem dele traz a URL inteira,
    e a URL da Bot API contém o token do bot (iria parar nos logs)."""

    def __init__(self, metodo: str, status: int, descricao: str):
        super().__init__(f"Telegram {metodo}: HTTP {status} {descricao}".strip())
        self.status = status


def _checar(resp: httpx.Response, metodo: str) -> None:
    if resp.is_success:
        return
    try:
        descricao = resp.json().get("description", "")
    except ValueError:
        descricao = ""
    raise TelegramErro(metodo, resp.status_code, descricao) from None


class Telegram:
    def __init__(self, token: str):
        self._token = token
        self._http = httpx.Client(base_url=f"{BASE}/bot{token}", timeout=20)

    def _post(self, metodo: str, **payload) -> dict:
        resp = self._http.post(f"/{metodo}", json={k: v for k, v in payload.items() if v is not None})
        _checar(resp, metodo)
        return resp.json()["result"]

    def enviar(self, chat_id: int, texto: str, botoes: list[list[dict]] | None = None) -> dict:
        markup = {"inline_keyboard": botoes} if botoes else None
        return self._post("sendMessage", chat_id=chat_id, text=texto, reply_markup=markup)

    def digitando(self, chat_id: int) -> None:
        """Mostra "digitando…" no chat (dura ~5 s ou até a próxima mensagem do bot)."""
        self._post("sendChatAction", chat_id=chat_id, action="typing")

    def enviar_foto(self, chat_id: int, png: bytes, legenda: str | None = None,
                    botoes: list[list[dict]] | None = None) -> dict:
        # sendPhoto com arquivo exige multipart (não JSON); a legenda aceita até 1024 caracteres.
        resp = self._http.post(
            "/sendPhoto",
            data={"chat_id": chat_id, **({"caption": legenda} if legenda else {}),
                  **({"reply_markup": json.dumps({"inline_keyboard": botoes})} if botoes else {})},
            files={"photo": ("resumo.png", png, "image/png")},
        )
        _checar(resp, "sendPhoto")
        return resp.json()["result"]

    def trocar_foto(self, chat_id: int, message_id: int, png: bytes, botoes: list[list[dict]] | None = None) -> dict:
        """Troca a imagem de uma mensagem já enviada (editMessageMedia; o arquivo vai como 'attach://')."""
        resp = self._http.post(
            "/editMessageMedia",
            data={"chat_id": chat_id, "message_id": message_id,
                  "media": json.dumps({"type": "photo", "media": "attach://foto"}),
                  **({"reply_markup": json.dumps({"inline_keyboard": botoes})} if botoes else {})},
            files={"foto": ("slide.png", png, "image/png")},
        )
        _checar(resp, "editMessageMedia")
        return resp.json()["result"]

    def editar(self, chat_id: int, message_id: int, texto: str) -> dict:
        return self._post("editMessageText", chat_id=chat_id, message_id=message_id, text=texto)

    def responder_callback(self, callback_id: str, texto: str | None = None) -> None:
        self._post("answerCallbackQuery", callback_query_id=callback_id, text=texto)

    def baixar_arquivo(self, file_id: str) -> bytes:
        caminho = self._post("getFile", file_id=file_id)["file_path"]
        resp = httpx.get(f"{BASE}/file/bot{self._token}/{caminho}", timeout=30)
        _checar(resp, "baixar_arquivo")
        return resp.content
