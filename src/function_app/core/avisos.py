"""Avisos mostrados junto ao cartão de confirmação de cada lançamento (feitos no código, não pelo modelo).

O lançamento sempre nasce pendente; o aviso só ajuda quem confirma a decidir. Nada aqui bloqueia o registro:
duas compras iguais no mesmo dia são legítimas.
"""
from datetime import date

from .models import Lancamento, Natureza, Status, Tipo, formatar_brl

PREFIXO_DUPLICADO = "⚠️ Parece igual"  # o aviso de duplicidade sobe para a 1ª linha e muda o botão
LIMITE_DIAS_ANTIGO = 90  # data mais antiga que isso costuma ser erro de leitura da foto ou do ano


def _dia(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def avisos_do_lancamento(lanc: Lancamento, existentes: list[Lancamento], hoje: date) -> list[str]:
    """`existentes`: lançamentos confirmados ou pendentes do mesmo usuário e mês, sem o próprio `lanc`."""
    avisos: list[str] = []
    for o in existentes:
        if o.id != lanc.id and o.tipo == lanc.tipo and o.valor_centavos == lanc.valor_centavos and o.data == lanc.data:
            situacao = "já confirmado" if o.status == Status.CONFIRMADO else "ainda pendente"
            avisos.append(f"{PREFIXO_DUPLICADO} a um lançamento {situacao}: {o.descricao} · {formatar_brl(o.valor_centavos)} · {_dia(o.data)}.")
            break
    if lanc.data > hoje:
        avisos.append(f"⚠️ Data no futuro ({_dia(lanc.data)}). Confira se está certa.")
    elif (hoje - lanc.data).days > LIMITE_DIAS_ANTIGO:
        avisos.append(f"⚠️ Data de {(hoje - lanc.data).days} dias atrás ({_dia(lanc.data)}). Confira se está certa.")
    elif lanc.mes != hoje.strftime("%Y-%m"):
        ano, mes = lanc.mes.split("-")
        avisos.append(f"⚠️ Cai em {mes}/{ano}, não no mês atual.")
    return avisos


def tem_duplicidade(avisos: list[str]) -> bool:
    return any(a.startswith(PREFIXO_DUPLICADO) for a in avisos)


def texto_confirmacao(lanc: Lancamento, avisos: list[str]) -> str:
    sinal = "-" if lanc.tipo == Tipo.DESPESA else "+"
    linhas = [
        f"{sinal}{formatar_brl(lanc.valor_centavos)} · {lanc.categoria} · {'fixa' if lanc.natureza == Natureza.FIXA else 'variável'}",
        f"{lanc.descricao} · {_dia(lanc.data)}",
    ]
    duplicados = [a for a in avisos if a.startswith(PREFIXO_DUPLICADO)]
    outros = [a for a in avisos if not a.startswith(PREFIXO_DUPLICADO)]
    return "\n".join(duplicados + linhas + outros)


def texto_cancelamento(lanc: Lancamento) -> str:
    return "Cancelar este lançamento?\n" + texto_confirmacao(lanc, [])
