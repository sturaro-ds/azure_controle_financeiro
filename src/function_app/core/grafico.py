"""Gráfico de planejado x realizado (despesas por categoria) como imagem PNG.

Usa a API orientada a objetos do matplotlib (Figure) com o backend Agg: não depende de tela
nem de estado global, então é seguro dentro de uma Function.
"""
from io import BytesIO

from matplotlib.figure import Figure
from matplotlib.patches import Patch

from .models import Natureza, Tipo, formatar_brl

MAX_CATEGORIAS = 10

COR_PLANEJADO = "#d9dde3"  # cinza claro: o "teto" do orçamento
COR_REALIZADO = "#2a6fdb"  # azul: gasto dentro do planejado
COR_ESTOURO = "#d64545"  # vermelho: gasto acima do planejado
COR_TEXTO = "#1f2933"

NOME_NATUREZA = {Natureza.FIXA: "fixa", Natureza.VARIAVEL: "variável"}


def _txt(texto: str) -> str:
    """O matplotlib interpreta o trecho entre dois '$' como fórmula; 'R$ 1 de R$ 2' precisa escapar."""
    return texto.replace("$", r"\$")


def _linhas_de_despesa(resumo: dict) -> list[dict]:
    linhas = [
        c for c in resumo["categorias"]
        if c["tipo"] == Tipo.DESPESA and (c["planejado_centavos"] > 0 or c["realizado_centavos"] > 0)
    ]
    por_categoria: dict[str, int] = {}
    for c in linhas:
        por_categoria[c["categoria"]] = por_categoria.get(c["categoria"], 0) + 1
    for c in linhas:
        c["rotulo"] = c["categoria"] if por_categoria[c["categoria"]] == 1 else f"{c['categoria']} ({NOME_NATUREZA[c['natureza']]})"
    linhas.sort(key=lambda c: max(c["realizado_centavos"], c["planejado_centavos"]), reverse=True)
    if len(linhas) > MAX_CATEGORIAS:
        resto = linhas[MAX_CATEGORIAS - 1:]
        linhas = linhas[: MAX_CATEGORIAS - 1] + [{
            "rotulo": f"Outras ({len(resto)})",
            "planejado_centavos": sum(c["planejado_centavos"] for c in resto),
            "realizado_centavos": sum(c["realizado_centavos"] for c in resto),
        }]
    return linhas


def gerar_png_despesas(resumo: dict, titulo: str) -> bytes | None:
    """Barras horizontais: faixa cinza = planejado, barra fina = realizado (vermelha se estourou).

    Devolve None quando não há despesas (nem planejadas nem realizadas) para desenhar.
    """
    linhas = _linhas_de_despesa(resumo)
    if not linhas:
        return None

    n = len(linhas)
    fig = Figure(figsize=(7.2, 1.5 + 0.55 * n), dpi=150, layout="constrained")
    ax = fig.subplots()

    maior = max(max(c["realizado_centavos"], c["planejado_centavos"]) for c in linhas) or 1
    for i, c in enumerate(linhas):
        plan, real = c["planejado_centavos"], c["realizado_centavos"]
        estourou = plan > 0 and real > plan
        if plan > 0:
            ax.barh(i, plan, height=0.72, color=COR_PLANEJADO, zorder=1)
        ax.barh(i, real, height=0.34, color=COR_ESTOURO if estourou else COR_REALIZADO, zorder=2)
        rotulo = f"{formatar_brl(real)} de {formatar_brl(plan)}" if plan > 0 else f"{formatar_brl(real)} (sem orçamento)"
        ax.text(max(plan, real) + maior * 0.02, i, _txt(rotulo), va="center", fontsize=8.5,
                color=COR_ESTOURO if estourou else COR_TEXTO)

    ax.set_yticks(range(n), [_txt(c["rotulo"]) for c in linhas], fontsize=9.5, color=COR_TEXTO)
    ax.invert_yaxis()
    ax.set_xlim(0, maior * 1.75)
    ax.set_xticks([])
    ax.tick_params(axis="y", length=0)
    for lado in ("top", "right", "bottom", "left"):
        ax.spines[lado].set_visible(False)

    ax.set_title(titulo, loc="left", fontsize=12, fontweight="bold", color=COR_TEXTO)
    fig.legend(
        handles=[Patch(color=COR_PLANEJADO, label="Planejado"), Patch(color=COR_REALIZADO, label="Realizado"),
                 Patch(color=COR_ESTOURO, label="Acima do planejado")],
        loc="outside lower right", fontsize=8, frameon=False, ncols=3,
    )

    buf = BytesIO()
    fig.savefig(buf, format="png")
    return buf.getvalue()
