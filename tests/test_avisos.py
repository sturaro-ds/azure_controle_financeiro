"""Avisos do cartão de confirmação: duplicidade, mês diferente, data futura e data muito antiga."""
from datetime import date

from core.avisos import avisos_do_lancamento, texto_confirmacao
from core.models import Lancamento, Natureza, Status, Tipo
from core.tools import Contexto, executar_tool

from test_tools import RepoFake, _usuario

HOJE = date(2026, 12, 13)


def _l(data=date(2026, 12, 10), valor=29267, status=Status.PENDENTE, tipo=Tipo.DESPESA, desc="WMS"):
    return Lancamento(userId="a", tipo=tipo, valor_centavos=valor, data=data, mes=data.strftime("%Y-%m"),
                      categoria="Mercado", descricao=desc, status=status)


def test_sem_aviso_quando_tudo_normal():
    assert avisos_do_lancamento(_l(), [], HOJE) == []


def test_duplicado_confirmado_e_pendente():
    novo = _l()
    conf = avisos_do_lancamento(novo, [_l(status=Status.CONFIRMADO)], HOJE)
    pend = avisos_do_lancamento(novo, [_l()], HOJE)
    assert len(conf) == 1 and "já confirmado" in conf[0] and "R$ 292,67" in conf[0] and "10/12/2026" in conf[0]
    assert len(pend) == 1 and "ainda pendente" in pend[0]


def test_nao_e_duplicado_se_muda_valor_data_ou_tipo():
    novo = _l()
    for outro in (_l(valor=100), _l(data=date(2026, 12, 11)), _l(tipo=Tipo.RECEITA)):
        assert avisos_do_lancamento(novo, [outro], HOJE) == []


def test_outro_mes_futuro_e_antigo():
    assert "11/2026" in avisos_do_lancamento(_l(date(2026, 11, 19)), [], HOJE)[0]
    assert "futuro" in avisos_do_lancamento(_l(date(2026, 12, 20)), [], HOJE)[0]
    antigo = avisos_do_lancamento(_l(date(2026, 8, 1)), [], HOJE)
    assert len(antigo) == 1 and "atrás" in antigo[0]  # só um aviso de data, sem repetir "outro mês"
    assert "09/2026" in avisos_do_lancamento(_l(date(2026, 9, 14)), [], HOJE)[0]  # 90 dias exatos ainda não é "antigo"


def test_texto_do_cartao_traz_os_avisos():
    texto = texto_confirmacao(_l(), ["⚠️ aviso"])
    assert texto.splitlines()[0].startswith("-R$ 292,67 · Mercado") and texto.endswith("⚠️ aviso")


def test_registrar_gera_aviso_de_duplicidade_pelo_repositorio():
    repo, ctx_args = RepoFake(), '{"tipo":"despesa","valor":292.67,"data":"2026-12-10","categoria":"Mercado","natureza":"variavel","descricao":"WMS","origem":"foto"}'
    ctx = Contexto(usuario=_usuario("a"), repo=repo, hoje=HOJE)
    executar_tool("registrar_lancamento", ctx_args, ctx)
    executar_tool("registrar_lancamento", ctx_args, ctx)  # a mesma foto enviada duas vezes
    primeiro, segundo = ctx.pendentes
    assert ctx.avisos[primeiro.id] == [] and "ainda pendente" in ctx.avisos[segundo.id][0]


def test_aviso_de_duplicidade_vai_para_a_primeira_linha_e_os_outros_ficam_embaixo():
    from core.avisos import tem_duplicidade
    dup = "⚠️ Parece igual a um lançamento já confirmado: Ônibus · R$ 5,30 · 14/12/2026."
    texto = texto_confirmacao(_l(), ["⚠️ Cai em 11/2026, não no mês atual.", dup])
    linhas = texto.splitlines()
    assert linhas[0] == dup and linhas[1].startswith("-R$ 292,67") and linhas[-1].startswith("⚠️ Cai em")
    assert tem_duplicidade([dup]) and not tem_duplicidade(["⚠️ Cai em 11/2026"])
