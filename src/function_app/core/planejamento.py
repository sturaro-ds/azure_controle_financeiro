"""Planejamento mensal: ver o plano de um mês e copiar o do mês anterior (sem herança automática silenciosa).

Fluxo do /planejar: mostra o plano do mês anterior com botões "Copiar tudo", "Copiar só as fixas" e "Começar do zero";
os ajustes depois são feitos conversando com o agente ("mercado variável 1300"). Nada é copiado sem o usuário tocar.
Tudo aqui é determinístico (sem modelo) e sempre recebe o `user_id` do cadastro, nunca do texto da mensagem.
"""
from .models import Natureza, Orcamento, Tipo, formatar_brl

PREFIXO_CALLBACK = "pl"  # callback_data: "pl:<t|f|z>:<AAAA-MM do mês de destino>"
MODOS = {"t": "tudo", "f": "fixas", "z": "zero"}

COMO_PLANEJAR = (
    "Para planejar, me diga pelo chat, por exemplo:\n"
    "• salário 6000 fixa\n"
    "• condomínio 980 fixa\n"
    "• mercado 1200 variável\n"
    "• transporte fixa 1150 e transporte variável 400"
)


def mes_anterior(mes: str) -> str:
    ano, m = (int(x) for x in mes.split("-"))
    return f"{ano - 1}-12" if m == 1 else f"{ano}-{m - 1:02d}"


def botoes(destino: str) -> list[list[dict]]:
    return [
        [{"text": "Copiar tudo", "callback_data": f"{PREFIXO_CALLBACK}:t:{destino}"}],
        [{"text": "Copiar só as fixas", "callback_data": f"{PREFIXO_CALLBACK}:f:{destino}"}],
        [{"text": "Começar do zero", "callback_data": f"{PREFIXO_CALLBACK}:z:{destino}"}],
    ]


def texto_do_plano(orcamentos: list[Orcamento], titulo: str) -> str:
    """Plano agrupado em receitas, despesas fixas e despesas variáveis, com totais e saldo planejado."""
    def grupo(tipo: Tipo, natureza: Natureza | None) -> list[Orcamento]:
        return sorted(
            (o for o in orcamentos if o.tipo == tipo and (natureza is None or o.natureza == natureza)),
            key=lambda o: o.categoria,
        )

    blocos = [("Receitas", grupo(Tipo.RECEITA, None)),
              ("Despesas fixas", grupo(Tipo.DESPESA, Natureza.FIXA)),
              ("Despesas variáveis", grupo(Tipo.DESPESA, Natureza.VARIAVEL))]
    linhas = [titulo]
    for nome, itens in blocos:
        if not itens:
            continue
        linhas.append(f"\n{nome}: {formatar_brl(sum(o.planejado_centavos for o in itens))}")
        linhas += [f"• {o.categoria}: {formatar_brl(o.planejado_centavos)}" for o in itens]
    receitas = sum(o.planejado_centavos for o in orcamentos if o.tipo == Tipo.RECEITA)
    despesas = sum(o.planejado_centavos for o in orcamentos if o.tipo == Tipo.DESPESA)
    linhas.append(f"\nSaldo planejado: {formatar_brl(receitas - despesas)}")
    return "\n".join(linhas)


def copiar_plano(repo, user_id: str, origem: str, destino: str, apenas_fixas: bool = False) -> int:
    """Copia as linhas do plano de `origem` para `destino` sem sobrescrever o que já existe. Devolve quantas copiou."""
    ja_existem = {o.id for o in repo.orcamentos_do_mes(user_id, destino)}
    copiadas = 0
    for o in repo.orcamentos_do_mes(user_id, origem):
        if apenas_fixas and o.natureza != Natureza.FIXA:
            continue
        novo_id = f"{destino}:{o.categoria}:{o.natureza}"
        if novo_id in ja_existem:
            continue
        repo.salvar_orcamento(o.model_copy(update={"id": novo_id, "mes": destino}))
        copiadas += 1
    return copiadas
