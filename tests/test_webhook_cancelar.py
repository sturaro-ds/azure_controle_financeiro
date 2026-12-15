"""Botões do cartão de cancelamento ('del:' e 'keep:'), com Telegram e repositório falsos."""
import function_app as fa
from core.models import Status
from test_tools import _confirmado
from test_webhook_planejar import _montar


def _clique(data, texto="Cancelar este lançamento?\n-R$ 87,50 · Mercado · variável\nExtra · 10/12/2026"):
    return {"id": "cb1", "data": data, "from": {"id": 1}, "message": {"chat": {"id": 10}, "message_id": 77, "text": texto}}


def test_botao_cancelar_muda_o_status_e_edita_o_cartao(monkeypatch):
    tg, repo = _montar(monkeypatch)
    l = _confirmado(repo, "a", 8750, "Extra")
    fa._tratar_callback(_clique(f"del:{l.id}"))
    assert l.status == Status.CANCELADO
    assert tg.editadas[0][2].startswith("🗑️ Cancelado\n-R$ 87,50") and tg.callbacks[-1][1] == "Cancelado"


def test_botao_manter_nao_altera_nada(monkeypatch):
    tg, repo = _montar(monkeypatch)
    l = _confirmado(repo, "a", 8750, "Extra")
    fa._tratar_callback(_clique(f"keep:{l.id}"))
    assert l.status == Status.CONFIRMADO and tg.editadas[0][2].startswith("↩️ Mantido")


def test_nao_cancela_lancamento_de_outro_usuario_nem_duas_vezes(monkeypatch):
    tg, repo = _montar(monkeypatch)
    do_outro = _confirmado(repo, "b", 500, "x")
    fa._tratar_callback(_clique(f"del:{do_outro.id}"))  # quem clica é o usuário "a" (telegram 1)
    assert do_outro.status == Status.CONFIRMADO and tg.callbacks[-1][1] == "Lançamento indisponível"
    meu = _confirmado(repo, "a", 100, "y")
    fa._tratar_callback(_clique(f"del:{meu.id}"))
    fa._tratar_callback(_clique(f"del:{meu.id}"))
    assert meu.status == Status.CANCELADO and tg.callbacks[-1][1] == "Lançamento indisponível"


def test_botao_cancela_tambem_lancamento_pendente(monkeypatch):
    tg, repo = _montar(monkeypatch)
    l = _confirmado(repo, "a", 4000, "Uber")
    l.status = Status.PENDENTE
    fa._tratar_callback(_clique(f"del:{l.id}"))
    assert l.status == Status.CANCELADO and tg.callbacks[-1][1] == "Cancelado"
