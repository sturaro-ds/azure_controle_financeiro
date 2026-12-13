"""Botão "Ver detalhes" do /resumo: mostra o botão e envia as imagens só do usuário que clicou."""
import function_app as fa
from test_comandos import _lanc
from test_manual import _montar, _msg


def _clique(data):
    return {"id": "cb1", "data": data, "from": {"id": 1}, "message": {"chat": {"id": 10}, "message_id": 5}}


def test_resumo_vem_com_botao_ver_detalhes_do_mes(monkeypatch):
    tg, repo = _montar(monkeypatch)
    repo.criar_lancamento(_lanc("a", 20000))
    fa._tratar_mensagem(_msg("/resumo 2026-12"))
    assert tg.fotos[0][2] == [[{"text": "Ver detalhes", "callback_data": "rd:2026-12"}]]


def test_botao_envia_uma_imagem_so_com_os_dados_de_quem_clicou(monkeypatch):
    tg, repo = _montar(monkeypatch)
    chamadas = []
    monkeypatch.setattr(fa, "detalhes_visuais", lambda r, uid, mes, nome="": chamadas.append((uid, mes, nome)) or [b"\x89PNG-1", b"\x89PNG-2"])
    fa._tratar_callback(_clique("rd:2026-12"))
    assert chamadas == [("a", "2026-12", "a")]  # userId do cadastro de quem clicou (telegram id 1)
    assert [f[1] for f in tg.fotos] == [b"\x89PNG-1", b"\x89PNG-2"]


def test_botao_recusa_mes_invalido_e_avisa_mes_vazio(monkeypatch):
    tg, repo = _montar(monkeypatch)
    fa._tratar_callback(_clique("rd:banana"))
    assert tg.callbacks[-1][1] == "Ação inválida" and tg.fotos == []
    fa._tratar_callback(_clique("rd:2026-12"))  # sem nenhum dado no mês
    assert tg.callbacks[-1][1] == "Nada para detalhar" and tg.fotos == []
