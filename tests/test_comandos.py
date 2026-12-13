"""Testes do /resumo: interpretação do mês, imagem e legenda (sem Azure nem Telegram)."""
from datetime import date

from core.comandos import interpretar_mes, nome_do_mes, nome_extenso, resumo_visual
from core.grafico import gerar_png_despesas
from core.models import Lancamento, Natureza, Orcamento, Status, Tipo
from core.tools import calcular_resumo
from test_tools import RepoFake

PNG = b"\x89PNG\r\n\x1a\n"
HOJE = date(2026, 12, 13)


def test_interpretar_mes():
    assert interpretar_mes("", HOJE) == "2026-12"
    assert interpretar_mes("2026-11", HOJE) == "2026-11"
    assert interpretar_mes("3/2026", HOJE) == "2026-03"
    assert interpretar_mes("2026-13", HOJE) is None
    assert interpretar_mes("banana", HOJE) is None
    assert nome_do_mes("2026-12") == "dez/2026"
    assert nome_extenso("2026-03") == "março de 2026"


def _lanc(uid, valor, cat="Mercado", tipo=Tipo.DESPESA, mes="2026-12", nat=Natureza.VARIAVEL):
    return Lancamento(userId=uid, tipo=tipo, valor_centavos=valor, data=date(2026, 12, 1), mes=mes,
                      categoria=cat, natureza=nat, descricao="x", status=Status.CONFIRMADO)


def _orc(uid, cat, valor, mes="2026-12", nat=Natureza.VARIAVEL):
    return Orcamento(id=f"{mes}:{cat}:{nat}", userId=uid, mes=mes, categoria=cat, natureza=nat,
                     planejado_centavos=valor)


def test_png_com_estouro_e_sem_orcamento():
    resumo = calcular_resumo(
        [_lanc("a", 150000), _lanc("a", 5000, "Lazer"), _lanc("a", 600000, "Salário", Tipo.RECEITA)],
        [_orc("a", "Mercado", 100000), _orc("a", "Moradia", 150000)],
    )
    png = gerar_png_despesas(resumo, "Despesas · dez/2026")
    assert png is not None and png.startswith(PNG) and len(png) > 5000


def test_png_agrupa_categorias_alem_do_limite():
    lanc = [_lanc("a", 1000 + i, f"Cat{i}") for i in range(15)]
    assert gerar_png_despesas(calcular_resumo(lanc, []), "t").startswith(PNG)


def test_sem_despesas_nao_gera_imagem():
    resumo = calcular_resumo([_lanc("a", 600000, "Salário", Tipo.RECEITA)], [])
    assert gerar_png_despesas(resumo, "t") is None


def test_resumo_visual_legenda_e_isolamento():
    repo = RepoFake()
    repo.criar_lancamento(_lanc("a", 20000))
    repo.criar_lancamento(_lanc("a", 600000, "Salário", Tipo.RECEITA))
    repo.criar_lancamento(_lanc("b", 99999))  # de outro usuário: não pode aparecer
    repo.salvar_orcamento(_orc("a", "Mercado", 120000))
    png, texto = resumo_visual(repo, "a", "2026-12")
    assert png.startswith(PNG)
    assert texto == "Resumo de dez/2026 · saldo do mês R$ 5.800,00"  # a imagem traz o resto
    assert "999" not in texto


def test_sem_despesas_a_legenda_completa_vai_em_texto():
    repo = RepoFake()
    repo.criar_lancamento(_lanc("a", 600000, "Salário", Tipo.RECEITA))
    png, texto = resumo_visual(repo, "a", "2026-12")
    assert png is None
    assert "Receitas: R$ 6.000,00" in texto and "Despesas: R$ 0,00" in texto and "Saldo do mês: R$ 6.000,00" in texto
    assert "fixas: R$ 0,00 (planejado R$ 0,00)" in texto
    assert "999" not in texto


def test_resumo_visual_mes_vazio():
    png, texto = resumo_visual(RepoFake(), "a", "2026-10")
    assert png is None and "out/2026" in texto


def test_cartao_renderiza_valores_com_dois_cifroes_e_cabe_no_limite_do_telegram():
    import struct
    resumo = calcular_resumo([_lanc("a", 150000)], [_orc("a", "Mercado", 100000)])
    png = gerar_png_despesas(resumo, "dezembro de 2026")
    largura, altura = struct.unpack(">II", png[16:24])
    assert largura == 849 and altura < 1280  # o Telegram reduz fotos com mais de 1280 px de lado


def test_fixa_no_valor_previsto_esta_em_dia_e_variavel_perto_do_limite_alerta():
    from core.grafico import AZUL, LARANJA, VERDE, VERMELHO, _estado
    assert _estado(100000, 100000, Natureza.FIXA)[1] == VERDE
    assert _estado(100000, 50000, Natureza.FIXA)[1] == AZUL
    assert _estado(100000, 90000, Natureza.VARIAVEL)[1] == LARANJA
    assert _estado(100000, 30000, Natureza.VARIAVEL)[1] == AZUL
    assert _estado(100000, 100001, Natureza.FIXA)[1] == VERMELHO


def test_cartao_pior_caso_com_dois_grupos_cabe_no_limite_do_telegram():
    import struct
    F = Natureza.FIXA
    lanc = [_lanc("a", 1000 * (i + 1), f"C{i}", nat=F if i % 2 else Natureza.VARIAVEL) for i in range(12)]
    orc = [_orc("a", f"C{i}", 2000 * (i + 1), nat=F if i % 2 else Natureza.VARIAVEL) for i in range(12)]
    png = gerar_png_despesas(calcular_resumo(lanc, orc), "dezembro de 2026", "Sturaro")
    assert struct.unpack(">II", png[16:24])[1] <= 1280
