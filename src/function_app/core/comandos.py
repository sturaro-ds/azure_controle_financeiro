"""Comandos do bot tratados pelo código, sem passar pelo modelo (rápidos, grátis e sem risco de erro de conta).

Hoje: /resumo [mês]  ->  imagem de planejado x realizado + legenda com os totais.
"""
import re
from datetime import date

from .grafico import gerar_png_despesas, gerar_pngs_detalhes
from .models import formatar_brl
from .tools import calcular_resumo

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
MESES_EXTENSO = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
                 "novembro", "dezembro"]
USO = "Use /resumo para o mês atual, ou /resumo 2026-11 (ou 11/2026) para outro mês."


def nome_do_mes(mes: str) -> str:
    ano, m = mes.split("-")
    return f"{MESES[int(m) - 1]}/{ano}"


def nome_extenso(mes: str) -> str:
    ano, m = mes.split("-")
    return f"{MESES_EXTENSO[int(m) - 1]} de {ano}"


def interpretar_mes(argumento: str, hoje: date) -> str | None:
    """'' -> mês atual; 'AAAA-MM' ou 'MM/AAAA' -> esse mês; qualquer outra coisa -> None."""
    arg = argumento.strip()
    if not arg:
        return hoje.strftime("%Y-%m")
    if (m := re.fullmatch(r"(\d{4})-(\d{1,2})", arg)):
        ano, mes = int(m[1]), int(m[2])
    elif (m := re.fullmatch(r"(\d{1,2})/(\d{4})", arg)):
        mes, ano = int(m[1]), int(m[2])
    else:
        return None
    return f"{ano:04d}-{mes:02d}" if 1 <= mes <= 12 else None


def projecao_visivel(resumo: dict, mes: str, hoje: date | None) -> dict | None:
    """A projeção só faz sentido no mês atual ou em meses futuros, e quando ainda falta algo do plano."""
    p = resumo["projecao"]
    if hoje is not None and mes < hoje.strftime("%Y-%m"):
        return None
    return p if p["falta_entrar"] or p["falta_sair"] else None


def _legenda_curta(resumo: dict, mes: str, projecao: dict | None = None) -> str:
    """Legenda da imagem (a imagem já traz os detalhes; este texto serve a leitores de tela e a quem copia)."""
    saldo = resumo["receitas"]["realizado"] - resumo["despesas"]["realizado"]
    texto = f"Resumo de {nome_do_mes(mes)} · saldo atual {formatar_brl(saldo)}"
    if projecao:
        texto += f" · projeção até o fim do mês {formatar_brl(projecao['saldo_projetado'])}"
    return texto


def _legenda(resumo: dict, mes: str) -> str:
    rec, desp = resumo["receitas"], resumo["despesas"]
    fixas, variaveis = resumo["despesas_fixas"], resumo["despesas_variaveis"]
    saldo = rec["realizado"] - desp["realizado"]

    def linha(rotulo: str, v: dict) -> str:
        return f"{rotulo}: {formatar_brl(v['realizado'])} (planejado {formatar_brl(v['planejado'])})"

    return "\n".join([
        f"Resumo de {nome_do_mes(mes)}",
        linha("Receitas", rec),
        linha("Despesas", desp),
        "  " + linha("fixas", fixas),
        "  " + linha("variáveis", variaveis),
        f"Saldo do mês: {formatar_brl(saldo)}",
    ])


def resumo_visual(repo, user_id: str, mes: str, nome: str = "", hoje: date | None = None) -> tuple[bytes | None, str]:
    """(imagem PNG ou None, texto). Só considera lançamentos confirmados, como a tool consultar_resumo."""
    lancamentos = repo.lancamentos_do_mes(user_id, mes)
    orcamentos = repo.orcamentos_do_mes(user_id, mes)
    if not lancamentos and not orcamentos:
        return None, f"Ainda não há lançamentos confirmados nem orçamento em {nome_do_mes(mes)}."
    resumo = calcular_resumo(lancamentos, orcamentos)
    projecao = projecao_visivel(resumo, mes, hoje)
    png = gerar_png_despesas(resumo, nome_extenso(mes), nome, projecao)
    return png, (_legenda_curta(resumo, mes, projecao) if png else _legenda(resumo, mes))


PREFIXO_DETALHES = "rd"  # callback_data do botão "Ver detalhes": "rd:<AAAA-MM>"


def botao_detalhes(mes: str) -> list[list[dict]]:
    return [[{"text": "Ver detalhes", "callback_data": f"{PREFIXO_DETALHES}:{mes}"}]]


def detalhes_visuais(repo, user_id: str, mes: str, nome: str = "") -> list[bytes]:
    """Imagens com todas as categorias do mês (camada 2 do /resumo). Lista vazia se o mês não tem nada."""
    resumo = calcular_resumo(repo.lancamentos_do_mes(user_id, mes), repo.orcamentos_do_mes(user_id, mes))
    if not resumo["categorias"]:
        return []
    return gerar_pngs_detalhes(resumo, nome_extenso(mes), nome)
