"""Comando /categorias e botões 'rc:'/'kc:' (exclusão de categoria), com Telegram e repositório falsos."""
import function_app as fa
from core import categorias
from test_webhook_planejar import _montar


def _clique(data):
    return {"id": "cb1", "data": data, "from": {"id": 1}, "message": {"chat": {"id": 10}, "message_id": 77, "text": "Excluir?"}}


def test_comando_lista_as_categorias(monkeypatch):
    tg, repo = _montar(monkeypatch)
    fa._tratar_mensagem({"chat": {"id": 10}, "from": {"id": 1}, "text": "/categorias"})
    assert "• Mercado" in tg.enviadas[0][1] and "criar categoria" in tg.enviadas[0][1]


def test_excluir_remove_da_lista_do_usuario_certo(monkeypatch):
    tg, repo = _montar(monkeypatch)
    a, b = repo.usuarios
    a.categorias += ["Pets"]
    b.categorias += ["Pets"]
    fa._tratar_callback(_clique(f"rc:{categorias.chave('Pets')}"))
    assert "Pets" not in a.categorias and "Pets" in b.categorias
    assert tg.editadas[0][2] == "🗑️ Categoria Pets excluída"


def test_manter_nao_altera_e_outros_nao_sai(monkeypatch):
    tg, repo = _montar(monkeypatch)
    a = repo.usuarios[0]
    a.categorias += ["Pets", "Outros"]
    fa._tratar_callback(_clique(f"kc:{categorias.chave('Pets')}"))
    fa._tratar_callback(_clique(f"rc:{categorias.chave('Outros')}"))
    assert "Pets" in a.categorias and "Outros" in a.categorias
    assert tg.callbacks[-1][1] == "Categoria não encontrada"
