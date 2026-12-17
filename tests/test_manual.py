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


def _callbacks(botoes):
    return [b["callback_data"] for linha in botoes for b in linha]


def test_menu_tem_um_botao_por_secao_e_comeca_pelo_guia_rapido():
    botoes = manual.botoes(0)
    assert botoes[0][0]["text"].startswith("▶") and len(botoes[0]) == 1
    assert _callbacks(botoes) == [f"mn:{sec['inicio']}" for sec in manual.SECOES]
    assert all(len(c) <= 64 for c in _callbacks(botoes))


def test_navegacao_fica_dentro_da_secao_e_sempre_ha_volta_ao_menu():
    comecar = manual.SECOES[0]
    ini, fim = comecar["inicio"], comecar["inicio"] + len(comecar["slides"]) - 1
    assert _callbacks(manual.botoes(ini)) == [f"mn:{ini}", f"mn:{ini}", f"mn:{ini + 1}", "mn:0"]
    assert _callbacks(manual.botoes(fim)) == [f"mn:{fim - 1}", f"mn:{fim}", f"mn:{fim}", "mn:0"]
    unico = manual.secao_do_slide(len(manual.SLIDES) - 1)
    assert len(unico["slides"]) == 1 and _callbacks(manual.botoes(len(manual.SLIDES) - 1)) == ["mn:0"]


def test_caminho_do_iniciante_tem_no_maximo_quatro_telas():
    assert len(manual.SECOES[0]["slides"]) <= 4


def test_indice_do_callback_valida():
    assert manual.indice_do_callback("mn:3") == 3
    for ruim in ("mn:99", "mn:-1", "mn:abc", "mn:"):
        assert manual.indice_do_callback(ruim) is None


def test_manual_e_ajuda_abrem_o_menu(monkeypatch):
    tg, _ = _montar(monkeypatch)
    for cmd in ("/manual", "/ajuda", "/manual@meu_bot"):
        fa._tratar_mensagem(_msg(cmd))
    assert len(tg.fotos) == 3 and tg.fotos[0][1] == manual.ler_slide(0) and tg.fotos[0][2] == manual.botoes(0)


def test_start_manda_boas_vindas_em_texto_com_botao_do_guia_rapido(monkeypatch):
    tg, _ = _montar(monkeypatch)
    fa._tratar_mensagem(_msg("/start"))
    _, texto, botoes = tg.enviadas[0]
    assert not tg.fotos and "Olá, a!" in texto and "mercado 87,50" in texto
    assert _callbacks(botoes) == [f"mn:{manual.SECOES[0]['inicio']}"]


def test_manual_so_para_usuarios_cadastrados(monkeypatch):
    tg, _ = _montar(monkeypatch)
    fa._tratar_mensagem(_msg("/manual", uid=999))
    assert not tg.fotos and "Usuário não cadastrado" in tg.enviadas[0][1]


def test_botao_navega_trocando_a_imagem(monkeypatch):
    tg, _ = _montar(monkeypatch)
    msg = {"chat": {"id": 10}, "message_id": 5, "photo": [{}]}
    fa._tratar_callback({"id": "c", "data": "mn:2", "from": {"id": 1}, "message": msg})
    assert tg.trocas == [(10, 5, manual.ler_slide(2), manual.botoes(2))] and tg.callbacks == [("c", None)]


def test_botao_da_boas_vindas_envia_o_slide_porque_a_mensagem_e_texto(monkeypatch):
    tg, _ = _montar(monkeypatch)
    fa._tratar_callback({"id": "c", "data": "mn:1", "from": {"id": 1}, "message": {"chat": {"id": 10}, "message_id": 5, "text": "Olá"}})
    assert not tg.trocas and tg.fotos == [(10, manual.ler_slide(1), manual.botoes(1))]


def test_botao_adulterado_e_recusado(monkeypatch):
    tg, _ = _montar(monkeypatch)
    fa._tratar_callback({"id": "c", "data": "mn:99", "from": {"id": 1}, "message": {"chat": {"id": 10}, "message_id": 5}})
    assert not tg.trocas and not tg.fotos and tg.callbacks == [("c", "Ação inválida")]
