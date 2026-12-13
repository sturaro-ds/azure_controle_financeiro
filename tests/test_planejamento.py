"""Testes do /planejar: mês anterior, texto do plano e cópia sem sobrescrever (sem Azure nem Telegram)."""
from core.models import Natureza, Orcamento, Tipo
from core.planejamento import botoes, copiar_plano, mes_anterior, texto_do_plano
from test_tools import RepoFake


def _orc(uid, cat, valor, nat=Natureza.VARIAVEL, mes="2026-11", tipo=Tipo.DESPESA):
    return Orcamento(id=f"{mes}:{cat}:{nat}", userId=uid, mes=mes, categoria=cat, natureza=nat, tipo=tipo, planejado_centavos=valor)


def _plano_de_novembro(repo, uid="a"):
    for o in (_orc(uid, "Moradia", 98000, Natureza.FIXA), _orc(uid, "Mercado", 100000),
              _orc(uid, "Salário", 600000, Natureza.FIXA, tipo=Tipo.RECEITA), _orc(uid, "Transporte", 40000)):
        repo.salvar_orcamento(o)


def test_mes_anterior_inclusive_na_virada_do_ano():
    assert mes_anterior("2026-12") == "2026-11"
    assert mes_anterior("2026-01") == "2025-12"


def test_copiar_tudo_cria_ids_do_mes_novo():
    repo = RepoFake()
    _plano_de_novembro(repo)
    assert copiar_plano(repo, "a", "2026-11", "2026-12") == 4
    novos = repo.orcamentos_do_mes("a", "2026-12")
    assert {o.id for o in novos} == {"2026-12:Moradia:fixa", "2026-12:Mercado:variavel",
                                     "2026-12:Salário:fixa", "2026-12:Transporte:variavel"}
    assert all(o.mes == "2026-12" for o in novos)
    assert len(repo.orcamentos_do_mes("a", "2026-11")) == 4  # o mês de origem não muda


def test_copiar_so_fixas_inclui_receita_fixa_e_ignora_variaveis():
    repo = RepoFake()
    _plano_de_novembro(repo)
    assert copiar_plano(repo, "a", "2026-11", "2026-12", apenas_fixas=True) == 2
    assert {o.categoria for o in repo.orcamentos_do_mes("a", "2026-12")} == {"Moradia", "Salário"}


def test_copiar_nao_sobrescreve_o_que_o_usuario_ja_ajustou():
    repo = RepoFake()
    _plano_de_novembro(repo)
    repo.salvar_orcamento(_orc("a", "Mercado", 130000, mes="2026-12"))  # já ajustado para 1.300
    assert copiar_plano(repo, "a", "2026-11", "2026-12") == 3
    mercado = next(o for o in repo.orcamentos_do_mes("a", "2026-12") if o.categoria == "Mercado")
    assert mercado.planejado_centavos == 130000
    assert copiar_plano(repo, "a", "2026-11", "2026-12") == 0  # clicar de novo não duplica nem altera


def test_copiar_so_enxerga_o_plano_do_proprio_usuario():
    repo = RepoFake()
    _plano_de_novembro(repo, "a")
    assert copiar_plano(repo, "b", "2026-11", "2026-12") == 0
    assert repo.orcamentos_do_mes("b", "2026-12") == []


def test_texto_do_plano_agrupa_e_calcula_saldo():
    repo = RepoFake()
    _plano_de_novembro(repo)
    texto = texto_do_plano(repo.orcamentos_do_mes("a", "2026-11"), "Planejamento de novembro de 2026")
    assert "Receitas: R$ 6.000,00\n• Salário: R$ 6.000,00" in texto
    assert "Despesas fixas: R$ 980,00\n• Moradia: R$ 980,00" in texto
    assert "Despesas variáveis: R$ 1.400,00" in texto
    assert texto.endswith("Saldo planejado: R$ 3.620,00")


def test_botoes_levam_o_mes_de_destino_no_callback():
    dados = [b["callback_data"] for linha in botoes("2026-12") for b in linha]
    assert dados == ["pl:t:2026-12", "pl:f:2026-12", "pl:z:2026-12"]
    assert all(len(d.encode()) <= 64 for d in dados)  # limite do Telegram
