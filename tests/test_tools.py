"""Testes das partes determinísticas (sem Azure): dinheiro, resumo e isolamento entre usuários."""
from datetime import date

from core.models import Lancamento, Natureza, Orcamento, Status, Tipo, Usuario, formatar_brl, para_centavos
from core.tools import Contexto, calcular_resumo, executar_tool


class RepoFake:
    """Simula o Cosmos indexando por (userId, id), como a partition key faz."""

    def __init__(self):
        self.lancamentos: dict[tuple[str, str], Lancamento] = {}
        self.orcamentos: dict[tuple[str, str], Orcamento] = {}

    def criar_lancamento(self, l):
        self.lancamentos[(l.userId, l.id)] = l

    def salvar_orcamento(self, o):
        self.orcamentos[(o.userId, o.id)] = o

    def salvar_usuario(self, u):
        self.usuario_salvo = u

    def obter_lancamento(self, uid, lid):
        return self.lancamentos.get((uid, lid))

    def lancamentos_ativos_com_prefixo(self, uid, prefixo):
        return [l for (u, i), l in self.lancamentos.items()
                if u == uid and i.startswith(prefixo) and l.status in (Status.CONFIRMADO, Status.PENDENTE)]

    def atualizar_status(self, uid, lid, status):
        l = self.lancamentos.get((uid, lid))
        if l:
            l.status = status
        return l

    def lancamentos_do_mes(self, uid, mes, status=Status.CONFIRMADO):
        return [l for (u, _), l in self.lancamentos.items() if u == uid and l.mes == mes and l.status == status]

    def orcamentos_do_mes(self, uid, mes):
        return [o for (u, _), o in self.orcamentos.items() if u == uid and o.mes == mes]


def _usuario(uid):
    return Usuario(id=uid, userId=uid, nome=uid, telegram_id=hash(uid) % 10**6, categorias=["Mercado", "Lazer", "Salário"])


def test_centavos_e_formatacao():
    assert para_centavos(87.5) == 8750
    assert para_centavos("0.1") + para_centavos("0.2") == 30
    assert formatar_brl(123456) == "R$ 1.234,56"


def test_registrar_cria_pendente_e_valida_categoria():
    repo, u = RepoFake(), _usuario("a")
    ctx = Contexto(usuario=u, repo=repo)
    ok = executar_tool("registrar_lancamento", '{"tipo":"despesa","valor":87.5,"data":"2026-12-10","categoria":"mercado","natureza":"variavel","descricao":"Extra","origem":"texto"}', ctx)
    assert ok["status"] == "pendente_confirmacao"
    assert ctx.pendentes[0].categoria == "Mercado" and ctx.pendentes[0].status == Status.PENDENTE
    erro = executar_tool("registrar_lancamento", '{"tipo":"despesa","valor":10,"data":"2026-12-10","categoria":"Viagem","natureza":"variavel","descricao":"x","origem":"texto"}', ctx)
    assert erro["erro"] == "categoria inválida"


def test_resumo_planejado_x_realizado():
    orc = [Orcamento(id="2026-12:Mercado:variavel", userId="a", mes="2026-12", categoria="Mercado", natureza=Natureza.VARIAVEL, planejado_centavos=100000)]
    lanc = [Lancamento(userId="a", tipo=Tipo.DESPESA, valor_centavos=30000, data=date(2026, 12, 1), mes="2026-12", categoria="Mercado", descricao="x", status=Status.CONFIRMADO)]
    r = calcular_resumo(lanc, orc)
    assert r["despesas"] == {"planejado": 100000, "realizado": 30000}
    assert r["categorias"][0]["saldo_centavos"] == 70000


def test_mesma_categoria_com_orcamentos_fixo_e_variavel():
    def orc(nat, valor):
        return Orcamento(id=f"2026-12:Transporte:{nat}", userId="a", mes="2026-12", categoria="Transporte",
                         natureza=Natureza(nat), planejado_centavos=valor)

    def lanc(nat, valor):
        return Lancamento(userId="a", tipo=Tipo.DESPESA, valor_centavos=valor, data=date(2026, 12, 1), mes="2026-12",
                          categoria="Transporte", natureza=Natureza(nat), descricao="x", status=Status.CONFIRMADO)

    r = calcular_resumo([lanc("fixa", 120000), lanc("variavel", 60000)], [orc("fixa", 120000), orc("variavel", 40000)])
    assert len(r["categorias"]) == 2  # duas linhas na mesma categoria, não uma só
    assert r["despesas_fixas"] == {"planejado": 120000, "realizado": 120000}
    assert r["despesas_variaveis"] == {"planejado": 40000, "realizado": 60000}
    assert r["despesas"] == {"planejado": 160000, "realizado": 180000}


def test_orcamentos_fixo_e_variavel_coexistem_no_repositorio():
    repo, ctx = RepoFake(), Contexto(usuario=_usuario("a"), repo=RepoFake())
    ctx.repo = repo
    for nat, valor in (("fixa", 1200), ("variavel", 400)):
        executar_tool("definir_orcamento", f'{{"mes":"2026-12","categoria":"Lazer","tipo":"despesa","natureza":"{nat}","valor":{valor}}}', ctx)
    assert len(repo.orcamentos_do_mes("a", "2026-12")) == 2


def test_usuario_nao_ve_dados_do_outro():
    repo = RepoFake()
    a, b = Contexto(usuario=_usuario("a"), repo=repo), Contexto(usuario=_usuario("b"), repo=repo)
    executar_tool("registrar_lancamento", '{"tipo":"despesa","valor":50,"data":"2026-12-10","categoria":"Lazer","natureza":"variavel","descricao":"cinema","origem":"texto"}', a)
    a.pendentes[0].status = Status.CONFIRMADO
    resumo_b = executar_tool("consultar_resumo", '{"mes":"2026-12","categoria":null}', b)
    assert resumo_b["categorias"] == []


def _confirmado(repo, uid, valor, desc, dia=10):
    l = Lancamento(userId=uid, tipo=Tipo.DESPESA, valor_centavos=valor, data=date(2026, 12, dia), mes="2026-12",
                   categoria="Mercado", descricao=desc, status=Status.CONFIRMADO)
    repo.criar_lancamento(l)
    return l


def test_listar_lancamentos_traz_confirmados_e_pendentes_so_do_proprio_usuario():
    repo = RepoFake()
    mio = _confirmado(repo, "a", 8750, "Extra")
    _confirmado(repo, "b", 999, "do outro")
    pend = _confirmado(repo, "a", 100, "pendente")
    pend.status = Status.PENDENTE
    r = executar_tool("listar_lancamentos", '{"mes":"2026-12","categoria":null}', Contexto(usuario=_usuario("a"), repo=repo))
    status = {i["id"]: i["status"] for i in r["lancamentos"]}
    assert status == {mio.id: "confirmado", pend.id: "pendente"}  # o do outro usuário não aparece
    item = next(i for i in r["lancamentos"] if i["id"] == mio.id)
    assert item["valor"] == "R$ 87,50" and item["data"] == "10/12/2026"


def test_cancelar_nao_apaga_so_prepara_o_cartao():
    repo = RepoFake()
    l = _confirmado(repo, "a", 8750, "Extra")
    ctx = Contexto(usuario=_usuario("a"), repo=repo)
    r = executar_tool("cancelar_lancamento", f'{{"lancamento_id":"{l.id}"}}', ctx)
    assert r["status"] == "aguardando_confirmacao_do_usuario"
    assert ctx.a_cancelar == [l] and l.status == Status.CONFIRMADO


def test_cancelar_lancamento_de_outro_usuario_ou_ja_cancelado_e_recusado():
    repo = RepoFake()
    do_outro = _confirmado(repo, "b", 500, "x")
    cancelado = _confirmado(repo, "a", 100, "y")
    cancelado.status = Status.CANCELADO
    ctx = Contexto(usuario=_usuario("a"), repo=repo)
    for lid in (do_outro.id, cancelado.id, "nao-existe"):
        assert "erro" in executar_tool("cancelar_lancamento", f'{{"lancamento_id":"{lid}"}}', ctx)
    assert ctx.a_cancelar == []


def test_cancelar_aceita_lancamento_pendente_pelo_id_ou_pelo_comeco():
    repo = RepoFake()
    pend = _confirmado(repo, "a", 4000, "Uber")
    pend.status = Status.PENDENTE
    ctx = Contexto(usuario=_usuario("a"), repo=repo)
    assert executar_tool("cancelar_lancamento", f'{{"lancamento_id":"{pend.id}"}}', ctx)["status"] == "aguardando_confirmacao_do_usuario"
    assert executar_tool("cancelar_lancamento", f'{{"lancamento_id":"{pend.id[:8]}"}}', ctx)["status"] == "aguardando_confirmacao_do_usuario"
    assert ctx.a_cancelar == [pend] and pend.status == Status.PENDENTE  # nada muda até o clique


def test_cancelar_aceita_o_comeco_do_id_quando_unico():
    repo = RepoFake()
    l = _confirmado(repo, "a", 8750, "Extra")
    ctx = Contexto(usuario=_usuario("a"), repo=repo)
    assert executar_tool("cancelar_lancamento", f'{{"lancamento_id":"{l.id[:8]}"}}', ctx)["status"] == "aguardando_confirmacao_do_usuario"
    assert ctx.a_cancelar == [l]
    assert "erro" in executar_tool("cancelar_lancamento", '{"lancamento_id":"abc"}', ctx)  # curto demais


def test_adicionar_categoria_valida_duplicada_e_nome_ruim():
    repo, u = RepoFake(), _usuario("a")
    ctx = Contexto(usuario=u, repo=repo)
    assert executar_tool("adicionar_categoria", '{"nome":"  Pets  "}', ctx)["criada"] == "Pets"
    assert "Pets" in u.categorias and repo.usuario_salvo is u
    for nome in ("pets", "", "a:b", "x" * 26):
        assert "erro" in executar_tool("adicionar_categoria", f'{{"nome":"{nome}"}}', ctx)


def test_remover_categoria_so_prepara_o_cartao_e_protege_outros():
    u = _usuario("a")
    u.categorias += ["Outros", "Pets"]
    ctx = Contexto(usuario=u, repo=RepoFake())
    r = executar_tool("remover_categoria", '{"nome":"pets"}', ctx)
    assert r["status"] == "aguardando_confirmacao_do_usuario" and ctx.a_remover == ["Pets"] and "Pets" in u.categorias
    assert "erro" in executar_tool("remover_categoria", '{"nome":"Outros"}', ctx)
    assert "erro" in executar_tool("remover_categoria", '{"nome":"Inexistente"}', ctx)
