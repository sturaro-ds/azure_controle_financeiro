"""Carrossel /manual: botões, navegação, envio e imagens geradas."""
import struct

import function_app as fa
from core import manual
from core.config import Settings
from test_webhook_planejar import RepoComUsuarios, TelegramFake, _usuario


class TelegramComFoto(TelegramFake):
    def __init__(self):
        super().__init__()
        self.fotos, self.trocas = [], []

    def enviar_foto(self, chat_id, png, legenda=None, botoes=None):
        self.fotos.append((chat_id, png, botoes))

    def trocar_foto(self, chat_id, message_id, png, botoes=None):
        self.trocas.append((chat_id, message_id, png, botoes))


def _montar(monkeypatch):
    tg, repo = TelegramComFoto(), RepoComUsuarios([_usuario("a", 1)])
    monkeypatch.setattr(fa, "_telegram", lambda: tg)
    monkeypatch.setattr(fa, "_repo", lambda: repo)
    monkeypatch.setattr(fa, "get_settings", lambda: Settings("", "", "", "agente", "", "orcamento", "America/Sao_Paulo"))
    return tg, repo


def _msg(texto, uid=1):
    return {"chat": {"id": 10}, "from": {"id": uid}, "text": texto}


def test_imagens_do_pacote_existem_e_cabem_no_telegram():
    for i in range(len(manual.SLIDES)):
        largura, altura = struct.unpack(">II", manual.ler_slide(i)[16:24])
        assert largura == 720 and altura <= 1280


def test_todos_os_slides_cabem_na_imagem():
    """gerar_slide falha com AssertionError se o texto passar da imagem; depois de mudar o texto, rode scripts/gerar_manual.py."""
    for i in range(len(manual.SLIDES)):
        assert manual.gerar_slide(i)[:4] == b"\x89PNG"


def test_botoes_nas_pontas_nao_saem_do_intervalo():
    n = len(manual.SLIDES)
    primeiro, ultimo = manual.botoes(0)[0], manual.botoes(n - 1)[0]
    assert [b["callback_data"] for b in primeiro] == ["mn:0", "mn:0", "mn:1"]
    assert [b["callback_data"] for b in ultimo] == [f"mn:{n - 2}", f"mn:{n - 1}", f"mn:{n - 1}"]
    assert all(len(b["callback_data"]) <= 64 for b in primeiro + ultimo)


def test_indice_do_callback_valida():
    assert manual.indice_do_callback("mn:3") == 3
    for ruim in ("mn:99", "mn:-1", "mn:abc", "mn:"):
        assert manual.indice_do_callback(ruim) is None


def test_comandos_abrem_o_manual_no_primeiro_slide(monkeypatch):
    tg, _ = _montar(monkeypatch)
    for cmd in ("/manual", "/start", "/ajuda", "/manual@meu_bot"):
        fa._tratar_mensagem(_msg(cmd))
    assert len(tg.fotos) == 4 and tg.fotos[0][1] == manual.ler_slide(0) and tg.fotos[0][2] == manual.botoes(0)


def test_manual_so_para_usuarios_cadastrados(monkeypatch):
    tg, _ = _montar(monkeypatch)
    fa._tratar_mensagem(_msg("/manual", uid=999))
    assert not tg.fotos and "Usuário não cadastrado" in tg.enviadas[0][1]


def test_botao_navega_trocando_a_imagem(monkeypatch):
    tg, _ = _montar(monkeypatch)
    fa._tratar_callback({"id": "c", "data": "mn:2", "from": {"id": 1}, "message": {"chat": {"id": 10}, "message_id": 5}})
    assert tg.trocas == [(10, 5, manual.ler_slide(2), manual.botoes(2))] and tg.callbacks == [("c", None)]


def test_botao_adulterado_e_recusado(monkeypatch):
    tg, _ = _montar(monkeypatch)
    fa._tratar_callback({"id": "c", "data": "mn:99", "from": {"id": 1}, "message": {"chat": {"id": 10}, "message_id": 5}})
    assert not tg.trocas and tg.callbacks == [("c", "Ação inválida")]
