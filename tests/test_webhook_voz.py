"""Mensagem de voz: transcrita e tratada como texto digitado, com Telegram, transcritor e agente falsos."""
import function_app as fa
from core.config import Settings
from test_webhook_planejar import _montar


class TelegramComAudio:
    """Estende o falso do /planejar com o download do arquivo."""

    def __init__(self, base):
        self._base = base

    def __getattr__(self, nome):
        return getattr(self._base, nome)

    def baixar_arquivo(self, file_id):
        return b"ogg-bytes"


class TranscritorFake:
    def __init__(self, texto="gastei quinze no mercado"):
        self.texto, self.recebido = texto, None

    def transcrever(self, audio):
        self.recebido = audio
        return self.texto


class AgenteFake:
    def __init__(self):
        self.textos = []

    def processar(self, ctx, texto, imagem=None):
        self.textos.append(texto)
        return "ok"


def _voz(**extra):
    return {"chat": {"id": 10}, "from": {"id": 1}, "voice": {"file_id": "f1", "duration": 5, "file_size": 20_000, **extra}}


def _preparar(monkeypatch, deployment="gpt-4o-transcribe", texto="gastei quinze no mercado"):
    tg, repo = _montar(monkeypatch)
    tg = TelegramComAudio(tg)
    transcritor, agente = TranscritorFake(texto), AgenteFake()
    monkeypatch.setattr(fa, "_telegram", lambda: tg)
    monkeypatch.setattr(fa, "_transcritor", lambda: transcritor)
    monkeypatch.setattr(fa, "_agente", lambda: agente)
    monkeypatch.setattr(fa, "get_settings",
                        lambda: Settings("", "", "", "agente", "", "orcamento", "America/Sao_Paulo", deployment))
    return tg, transcritor, agente


def test_voz_vira_texto_para_o_agente_e_o_usuario_ve_o_que_foi_entendido(monkeypatch):
    tg, transcritor, agente = _preparar(monkeypatch)
    fa._tratar_mensagem(_voz())
    assert transcritor.recebido == b"ogg-bytes" and agente.textos == ["gastei quinze no mercado"]
    assert tg.enviadas[0][1] == '🎙️ Entendi: "gastei quinze no mercado"' and tg.enviadas[1][1] == "ok"


def test_voz_com_transcricao_vazia_pede_para_repetir(monkeypatch):
    tg, _, agente = _preparar(monkeypatch, texto="")
    fa._tratar_mensagem(_voz())
    assert "Não consegui entender" in tg.enviadas[0][1] and agente.textos == []


def test_voz_longa_demais_e_recusada_sem_transcrever(monkeypatch):
    tg, transcritor, agente = _preparar(monkeypatch)
    fa._tratar_mensagem(_voz(duration=120))
    assert "muito longo" in tg.enviadas[0][1] and transcritor.recebido is None and agente.textos == []


def test_voz_sem_deployment_configurado_mantem_o_aviso_antigo(monkeypatch):
    tg, transcritor, agente = _preparar(monkeypatch, deployment="")
    fa._tratar_mensagem(_voz())
    assert tg.enviadas[0][1] == "Por enquanto entendo texto e foto." and transcritor.recebido is None


def test_voz_dita_como_comando_nao_aciona_o_comando(monkeypatch):
    _, _, agente = _preparar(monkeypatch, texto="/resumo")
    fa._tratar_mensagem(_voz())
    assert agente.textos == ["/resumo"]  # vai ao agente como fala, não executa o /resumo
