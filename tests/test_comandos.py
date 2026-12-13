"""Testes do /resumo: interpretação do mês, imagem e legenda (sem Azure nem Telegram)."""
from datetime import date

from core.comandos import interpretar_mes, nome_do_mes, resumo_visual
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
    assert "Receitas: R$ 6.000,00" in texto
    assert "Despesas: R$ 200,00 (planejado R$ 1.200,00)" in texto
    assert "Saldo do mês: R$ 5.800,00" in texto
    assert "fixas: R$ 0,00 (planejado R$ 0,00)" in texto
    assert "variáveis: R$ 200,00 (planejado R$ 1.200,00)" in texto
    assert "999" not in texto


def test_resumo_visual_mes_vazio():
    png, texto = resumo_visual(RepoFake(), "a", "2026-10")
    assert png is None and "out/2026" in texto


def test_rotulo_com_dois_cifroes_nao_vira_formula():
    from core.grafico import _txt
    assert _txt("R$ 1.500,00 de R$ 1.000,00") == r"R\$ 1.500,00 de R\$ 1.000,00"


def test_categoria_com_fixa_e_variavel_vira_duas_barras_rotuladas():
    from core.grafico import _linhas_de_despesa
    resumo = calcular_resumo(
        [_lanc("a", 120000, "Transporte", nat=Natureza.FIXA), _lanc("a", 6000, "Transporte"), _lanc("a", 100, "Lazer")],
        [_orc("a", "Transporte", 120000, nat=Natureza.FIXA)],
    )
    rotulos = {c["rotulo"] for c in _linhas_de_despesa(resumo)}
    assert rotulos == {"Transporte (fixa)", "Transporte (variável)", "Lazer"}
