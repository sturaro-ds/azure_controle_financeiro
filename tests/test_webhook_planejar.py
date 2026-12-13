"""Manipuladores do /planejar, dos botões 'pl:' e do lembrete mensal, com Telegram e repositório falsos."""
import function_app as fa
from core.config import Settings
from core.models import Natureza, Orcamento, Tipo, Usuario
from test_tools import RepoFake


class TelegramFake:
    def __init__(self):
        self.enviadas, self.editadas, self.callbacks = [], [], []

    def enviar(self, chat_id, texto, botoes=None):
        self.enviadas.append((chat_id, texto, botoes))

    def editar(self, chat_id, message_id, texto):
        self.editadas.append((chat_id, message_id, texto))

    def responder_callback(self, callback_id, texto=None):
        self.callbacks.append((callback_id, texto))


class RepoComUsuarios(RepoFake):
    def __init__(self, usuarios):
        super().__init__()
        self.usuarios = usuarios

    def usuario_por_telegram(self, telegram_id):
        return next((u for u in self.usuarios if u.telegram_id == telegram_id), None)

    def listar_usuarios(self):
        return self.usuarios


def _usuario(uid, tid):
    return Usuario(id=uid, userId=uid, nome=uid, telegram_id=tid, categorias=["Mercado"])


def _orc(uid, cat, valor, nat, mes):
    return Orcamento(id=f"{mes}:{cat}:{nat}", userId=uid, mes=mes, categoria=cat, natureza=nat, planejado_centavos=valor)


def _montar(monkeypatch):
    tg, repo = TelegramFake(), RepoComUsuarios([_usuario("a", 1), _usuario("b", 2)])
    monkeypatch.setattr(fa, "_telegram", lambda: tg)
    monkeypatch.setattr(fa, "_repo", lambda: repo)
    monkeypatch.setattr(fa, "get_settings", lambda: Settings("", "", "", "agente", "", "orcamento", "America/Sao_Paulo"))
    return tg, repo


def test_planejar_sem_nada_explica_como_comecar(monkeypatch):
    tg, repo = _montar(monkeypatch)
    fa._tratar_planejar(10, repo.usuarios[0], "2026-12")
    assert "Ainda não há planejamento" in tg.enviadas[0][1] and tg.enviadas[0][2] is None


def test_planejar_oferece_copiar_o_mes_anterior_com_botoes(monkeypatch):
    tg, repo = _montar(monkeypatch)
    repo.salvar_orcamento(_orc("a", "Moradia", 98000, Natureza.FIXA, "2026-11"))
    fa._tratar_planejar(10, repo.usuarios[0], "2026-12")
    _, texto, botoes = tg.enviadas[0]
    assert "dezembro de 2026 ainda não tem planejamento" in texto and "Moradia: R$ 980,00" in texto
    assert [b["callback_data"] for linha in botoes for b in linha] == ["pl:t:2026-12", "pl:f:2026-12", "pl:z:2026-12"]


def test_planejar_com_mes_ja_planejado_mostra_o_plano_sem_botoes(monkeypatch):
    tg, repo = _montar(monkeypatch)
    repo.salvar_orcamento(_orc("a", "Mercado", 100000, Natureza.VARIAVEL, "2026-12"))
    fa._tratar_planejar(10, repo.usuarios[0], "2026-12")
    assert "Mercado: R$ 1.000,00" in tg.enviadas[0][1] and tg.enviadas[0][2] is None


def test_planejar_mes_invalido(monkeypatch):
    tg, repo = _montar(monkeypatch)
    fa._tratar_planejar(10, repo.usuarios[0], "banana")
    assert "/planejar" in tg.enviadas[0][1]


def _clique(data):
    return {"id": "cb1", "data": data, "from": {"id": 1}, "message": {"chat": {"id": 10}, "message_id": 77}}


def test_botao_copiar_tudo_grava_e_edita_a_mensagem(monkeypatch):
    tg, repo = _montar(monkeypatch)
    repo.salvar_orcamento(_orc("a", "Moradia", 98000, Natureza.FIXA, "2026-11"))
    repo.salvar_orcamento(_orc("a", "Mercado", 100000, Natureza.VARIAVEL, "2026-11"))
    fa._tratar_callback(_clique("pl:t:2026-12"))
    assert len(repo.orcamentos_do_mes("a", "2026-12")) == 2
    assert "Copiei 2 linha(s) de nov/2026 para dez/2026" in tg.editadas[0][2] and tg.callbacks[-1][1] == "Copiado"


def test_botao_so_fixas_e_botao_zero(monkeypatch):
    tg, repo = _montar(monkeypatch)
    repo.salvar_orcamento(_orc("a", "Moradia", 98000, Natureza.FIXA, "2026-11"))
    repo.salvar_orcamento(_orc("a", "Mercado", 100000, Natureza.VARIAVEL, "2026-11"))
    fa._tratar_callback(_clique("pl:f:2026-12"))
    assert [o.categoria for o in repo.orcamentos_do_mes("a", "2026-12")] == ["Moradia"]
    fa._tratar_callback(_clique("pl:z:2026-01"))
    assert "em branco" in tg.editadas[-1][2] and repo.orcamentos_do_mes("a", "2026-01") == []


def test_botao_com_dados_adulterados_e_recusado(monkeypatch):
    tg, repo = _montar(monkeypatch)
    repo.salvar_orcamento(_orc("a", "Moradia", 98000, Natureza.FIXA, "2026-11"))
    fa._tratar_callback(_clique("pl:t:2026-13"))
    fa._tratar_callback(_clique("pl:x:2026-12"))
    assert tg.callbacks == [("cb1", "Ação inválida"), ("cb1", "Ação inválida")] and not repo.orcamentos_do_mes("a", "2026-12")


def test_lembrete_envia_para_todos_e_uma_falha_nao_derruba_os_outros(monkeypatch):
    tg, repo = _montar(monkeypatch)
    original = tg.enviar

    def enviar(chat_id, texto, botoes=None):
        if chat_id == 1:
            raise RuntimeError("bot bloqueado")
        original(chat_id, texto, botoes)

    tg.enviar = enviar
    fa.lembrete_mensal.build().get_user_function()(None)
    assert [c for c, *_ in tg.enviadas] == [2] and "/planejar" in tg.enviadas[0][1]
