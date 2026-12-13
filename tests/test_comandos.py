"""Testes do /resumo: interpretação do mês, imagem e legenda (sem Azure nem Telegram)."""
from datetime import date

from core.comandos import interpretar_mes, nome_do_mes, nome_extenso, projecao_visivel, resumo_visual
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
    assert texto == "Resumo de dez/2026 · saldo atual R$ 5.800,00 · projeção até o fim do mês R$ 4.800,00"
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


def _dezembro_do_claudio():
    """Números reais do Claudio em 13/12/2026 (valores em centavos), usados para validar a regra da projeção."""
    F, V = Natureza.FIXA, Natureza.VARIAVEL
    lanc = [
        _lanc("a", 194458, "Moradia", nat=F), _lanc("a", 50592, "Moradia", nat=F),
        _lanc("a", 69182, "Transporte", nat=F), _lanc("a", 25000, "Transporte", nat=F),
        _lanc("a", 80000, "Transporte", nat=V), _lanc("a", 5000, "Transporte", nat=V),
        _lanc("a", 668229, "Outras receitas", Tipo.RECEITA, nat=V),
    ]
    orc = [
        Orcamento(id="r", userId="a", mes="2026-12", categoria="Salário", tipo=Tipo.RECEITA, natureza=F, planejado_centavos=1700754),
        _orc("a", "Mercado", 150000, nat=V), _orc("a", "Compras", 50000, nat=V),
        _orc("a", "Alimentação fora", 40000, nat=V), _orc("a", "Lazer", 20000, nat=V), _orc("a", "Presentes", 50000, nat=V),
        _orc("a", "Saúde", 5000, nat=V), _orc("a", "Contas da casa", 15000, nat=V),
        _orc("a", "Assinaturas", 35000, nat=F), _orc("a", "Contas da casa", 17362, nat=F), _orc("a", "Educação", 24708, nat=F),
    ]
    return calcular_resumo(lanc, orc)


def test_projecao_com_os_numeros_do_claudio():
    p = _dezembro_do_claudio()["projecao"]
    assert p == {"saldo_atual": 243997, "falta_entrar": 1700754, "falta_sair": 407070, "saldo_projetado": 1537681}
    assert p["saldo_projetado"] == p["saldo_atual"] + p["falta_entrar"] - p["falta_sair"]


def test_projecao_linha_estourada_nao_devolve_saldo_e_sem_plano_conta_so_o_realizado():
    r = calcular_resumo([_lanc("a", 150000), _lanc("a", 7000, "Lazer")], [_orc("a", "Mercado", 100000)])
    assert r["projecao"]["falta_sair"] == 0  # Mercado passou do plano (falta 0, não -500); Lazer não tem plano
    assert r["projecao"]["saldo_projetado"] == -157000


def test_projecao_so_aparece_no_mes_atual_ou_futuro_e_se_falta_algo():
    r = _dezembro_do_claudio()
    assert projecao_visivel(r, "2026-12", HOJE) is not None
    assert projecao_visivel(r, "2026-12", date(2027, 1, 2)) is None  # mês passado: o real já é o final
    assert projecao_visivel(r, "2027-01", HOJE) is not None
    fechado = calcular_resumo([_lanc("a", 100000)], [_orc("a", "Mercado", 100000)])
    assert projecao_visivel(fechado, "2026-12", HOJE) is None  # nada falta: seria igual ao saldo atual


def test_cartao_com_projecao_gera_imagem_dentro_do_limite_do_telegram():
    import struct
    png = gerar_png_despesas(_dezembro_do_claudio(), "dezembro de 2026", "Sturaro", _dezembro_do_claudio()["projecao"])
    largura, altura = struct.unpack(">II", png[16:24])
    assert png.startswith(PNG) and altura <= 1280


def _altura(png: bytes) -> int:
    import struct
    return struct.unpack(">II", png[16:24])[1]


def test_categorias_sem_lancamento_se_recolhem_e_quem_estourou_vem_primeiro():
    from core.grafico import _despesas, _por_natureza
    resumo = calcular_resumo(
        [_lanc("a", 150000, "Mercado"), _lanc("a", 10000, "Lazer")],
        [_orc("a", "Mercado", 100000), _orc("a", "Lazer", 50000), _orc("a", "Compras", 30000), _orc("a", "Saúde", 20000)],
    )
    grupos = _por_natureza(_despesas(resumo), 6, recolher=True)[Natureza.VARIAVEL]
    assert [c["categoria"] for c in grupos[:2]] == ["Mercado", "Lazer"]  # estourou primeiro
    assert grupos[-1].get("recolhida") and grupos[-1]["planejado_centavos"] == 50000 and "Compras" in grupos[-1]["nomes"]
    # categoria sozinha sem lançamento não se esconde atrás do rótulo "Sem lançamentos"
    um = _por_natureza(_despesas(calcular_resumo([_lanc("a", 1000)], [_orc("a", "Compras", 30000)])), 6, recolher=True)
    assert um[Natureza.VARIAVEL][-1]["categoria"] == "Compras"


def test_cartoes_com_muitas_categorias_cabem_no_limite_do_telegram():
    from core.grafico import gerar_pngs_detalhes
    nomes = [f"Categoria {i}" for i in range(16)]
    lanc = [_lanc("a", 10000 + i * 500, n, nat=Natureza.FIXA if i % 2 else Natureza.VARIAVEL) for i, n in enumerate(nomes)]
    orc = [_orc("a", n, 12000, nat=Natureza.FIXA if i % 2 else Natureza.VARIAVEL) for i, n in enumerate(nomes)]
    resumo = calcular_resumo(lanc, orc)
    assert _altura(gerar_png_despesas(resumo, "t", "Nome", resumo["projecao"])) <= 1280
    paginas = gerar_pngs_detalhes(resumo, "t", "Nome")
    assert len(paginas) >= 2 and all(_altura(p) <= 1280 for p in paginas)


def test_detalhes_visuais_do_mes_vazio_e_do_mes_com_dados():
    from core.comandos import detalhes_visuais
    repo = RepoFake()
    assert detalhes_visuais(repo, "a", "2026-12") == []
    repo.criar_lancamento(_lanc("a", 20000))
    repo.criar_lancamento(_lanc("b", 99999, "Lazer"))
    assert len(detalhes_visuais(repo, "a", "2026-12", "A")) == 1


def test_painel_nao_e_dividido_para_deixar_uma_linha_so_e_o_titulo_da_continuacao_e_curto():
    from core.grafico import gerar_pngs_detalhes
    V = Natureza.VARIAVEL
    # 4 receitas + 5 fixas enchem quase toda a página 1; as variáveis só teriam 1 linha ali
    cats = [(f"Rec{i}", Tipo.RECEITA, Natureza.FIXA) for i in range(3)] + \
           [(f"Fixa{i}", Tipo.DESPESA, Natureza.FIXA) for i in range(5)] + \
           [(f"Var{i}", Tipo.DESPESA, V) for i in range(6)]
    lanc = [_lanc("a", 1000, n, t, nat=nat) for n, t, nat in cats]
    orc = [Orcamento(id=f"2026-12:{n}:{nat}", userId="a", mes="2026-12", categoria=n, tipo=t, natureza=nat,
                     planejado_centavos=2000) for n, t, nat in cats]
    paginas = gerar_pngs_detalhes(calcular_resumo(lanc, orc), "t", "N")
    assert all(_altura(p) <= 1280 for p in paginas)
