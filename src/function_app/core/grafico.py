"""Cartão de resumo do mês como imagem PNG: número em destaque + lista de medidores por categoria.

Decisões de design (HIG da Apple, "Charting data", e a skill de dataviz):
- O dado é o elemento mais proeminente; rótulos e eixos só dão contexto. Sem eixos, sem grade, sem legenda:
  cada medidor tem o nome, os valores e o estado escritos ao lado (a cor nunca é a única pista).
- Várias razões, cada uma contra o seu limite = lista de medidores, com a barra embaixo do nome (tela de celular).
- A cor do preenchimento carrega a gravidade: azul (ok) -> laranja (perto do limite) -> vermelho (estourou).
- Um único número em destaque (saldo do mês).
- Visual do iOS no modo escuro, em pontos de uma tela de 390 pt: o Telegram mostra a imagem na largura do chat,
  então os tamanhos de fonte já saem próximos aos do app.

Usa só a API orientada a objetos do matplotlib (Figure + Agg): sem tela e sem estado global, seguro numa Function.
"""
from io import BytesIO
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties
from matplotlib.patches import FancyBboxPatch

from .models import Natureza, Tipo, formatar_brl

MAX_LINHAS = 7  # o Telegram reduz fotos acima de 1280 px de lado; 7 linhas cabem sem reduzir
LARGURA = 460.0  # pontos; mais largo que 390 para o Telegram preencher o balão em vez de borrar as laterais
DPI = 133  # 460 pt -> ~850 px de largura; com MAX_LINHAS a imagem fica abaixo de 1280 px de altura

# Cores do iOS no modo escuro (valores de referência; a Apple avisa que podem mudar entre versões).
FUNDO = "#1c1c1e"
TRILHO = "#2c2c2e"
LINHA = "#38383a"
TEXTO = "#ffffff"
TEXTO_SECUNDARIO = "#98989f"
AZUL = "#0a84ff"
LARANJA = "#ff9f0a"
VERMELHO = "#ff453a"
VERDE = "#30d158"

LIMITE_ATENCAO = 0.80  # a partir de 80% do planejado o medidor fica laranja

NOME_NATUREZA = {Natureza.FIXA: "fixa", Natureza.VARIAVEL: "variável"}
_FONTES = Path(__file__).parent / "fonts"


def _fonte(tamanho: float, forte: bool = False) -> FontProperties:
    """Inter (a livre mais próxima da SF da Apple); se o arquivo faltar, cai na fonte padrão do matplotlib."""
    arquivo = _FONTES / ("Inter-SemiBold.otf" if forte else "Inter-Regular.otf")
    if arquivo.exists():
        return FontProperties(fname=str(arquivo), size=tamanho)
    return FontProperties(size=tamanho, weight="semibold" if forte else "normal")


def brl_curto(centavos: int) -> str:
    """R$ 1.000 (sem centavos quando redondo) ou R$ 87,55."""
    texto = formatar_brl(centavos)
    return texto[:-3] if centavos % 100 == 0 else texto


def _linhas_de_despesa(resumo: dict) -> list[dict]:
    linhas = [
        dict(c) for c in resumo["categorias"]
        if c["tipo"] == Tipo.DESPESA and (c["planejado_centavos"] > 0 or c["realizado_centavos"] > 0)
    ]
    por_categoria: dict[str, int] = {}
    for c in linhas:
        por_categoria[c["categoria"]] = por_categoria.get(c["categoria"], 0) + 1
    for c in linhas:
        c["rotulo"] = c["categoria"] if por_categoria[c["categoria"]] == 1 else f"{c['categoria']} ({NOME_NATUREZA[c['natureza']]})"
    linhas.sort(key=lambda c: max(c["realizado_centavos"], c["planejado_centavos"]), reverse=True)
    if len(linhas) > MAX_LINHAS:
        resto = linhas[MAX_LINHAS - 1:]
        linhas = linhas[: MAX_LINHAS - 1] + [{
            "rotulo": f"Outras ({len(resto)})",
            "planejado_centavos": sum(c["planejado_centavos"] for c in resto),
            "realizado_centavos": sum(c["realizado_centavos"] for c in resto),
        }]
    return linhas


def _estado(planejado: int, realizado: int, natureza=None) -> tuple[float, str, str, str]:
    """(fração do medidor 0..1, cor do preenchimento, texto de estado, cor do texto de estado).

    Despesa fixa que chega exatamente ao previsto está em dia (não é alerta); só a variável pede atenção ao se aproximar.
    """
    if planejado <= 0:
        return 0.0, TRILHO, "Sem orçamento definido", TEXTO_SECUNDARIO
    uso = realizado / planejado
    if uso > 1:
        return 1.0, VERMELHO, f"Acima em {brl_curto(realizado - planejado)} · {round(uso * 100)}%", VERMELHO
    restam = f"restam {brl_curto(planejado - realizado)}"
    if natureza == Natureza.FIXA:
        if uso >= 1:
            return 1.0, VERDE, "Em dia", VERDE
        return uso, AZUL, f"{round(uso * 100)}% lançado · {restam}", TEXTO_SECUNDARIO
    if uso >= LIMITE_ATENCAO:
        return uso, LARANJA, f"{round(uso * 100)}% usado · {restam}", LARANJA
    return uso, AZUL, f"{round(uso * 100)}% usado · {restam}", TEXTO_SECUNDARIO


def _barra(ax, x: float, y: float, largura: float, altura: float, cor: str) -> None:
    ax.add_patch(FancyBboxPatch(
        (x, y), largura, altura, boxstyle=f"round,pad=0,rounding_size={altura / 2}",
        facecolor=cor, edgecolor="none",
    ))


def gerar_png_despesas(resumo: dict, titulo: str) -> bytes | None:
    """Cartão do mês. Devolve None quando não há despesas (planejadas ou realizadas) para listar."""
    linhas = _linhas_de_despesa(resumo)
    if not linhas:
        return None

    margem, topo_lista = 26.0, 214.0
    passo_com_barra, passo_sem_barra = 64.0, 48.0
    altura = topo_lista + 24 + sum(passo_com_barra if c["planejado_centavos"] > 0 else passo_sem_barra for c in linhas) + 4
    fig = Figure(figsize=(LARGURA / 72, altura / 72), dpi=DPI, facecolor=FUNDO)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, LARGURA)
    ax.set_ylim(altura, 0)
    ax.axis("off")

    def texto(x, y, s, tam, cor=TEXTO, forte=False, alinhar="left"):
        # parse_math=False: o "$" de "R$" não pode virar fórmula do matplotlib
        ax.text(x, y, s, fontproperties=_fonte(tam, forte), color=cor, ha=alinhar, va="baseline", parse_math=False)

    rec, desp = resumo["receitas"], resumo["despesas"]
    fixas, variaveis = resumo["despesas_fixas"], resumo["despesas_variaveis"]
    saldo = rec["realizado"] - desp["realizado"]

    # --- cabeçalho: mês, número em destaque, contexto
    texto(margem, 38, titulo, 15, TEXTO_SECUNDARIO, forte=True)
    sinal = "-" if saldo < 0 else ""
    texto(margem, 92, f"{sinal}{brl_curto(abs(saldo))}", 46, VERMELHO if saldo < 0 else TEXTO, forte=True)
    texto(margem, 116, "saldo do mês (receitas − despesas)", 12.5, TEXTO_SECUNDARIO)
    texto(margem, 146, f"Receitas {brl_curto(rec['realizado'])} · plano {brl_curto(rec['planejado'])}", 13.5, TEXTO_SECUNDARIO)
    texto(margem, 168, f"Fixas {brl_curto(fixas['realizado'])} · Variáveis {brl_curto(variaveis['realizado'])}", 13.5, TEXTO_SECUNDARIO)
    ax.plot([margem, LARGURA - margem], [186, 186], color=LINHA, linewidth=0.6)

    # --- lista de medidores
    texto(margem, topo_lista - 6, "Despesas", 13, TEXTO_SECUNDARIO, forte=True)
    texto(LARGURA - margem, topo_lista - 6, f"{brl_curto(desp['realizado'])} · plano {brl_curto(desp['planejado'])}",
          13, TEXTO_SECUNDARIO, alinhar="right")
    largura_barra = LARGURA - 2 * margem
    y = topo_lista + 24
    for c in linhas:
        plan, real = c["planejado_centavos"], c["realizado_centavos"]
        fracao, cor, estado, cor_estado = _estado(plan, real, c.get("natureza"))
        texto(margem, y, c["rotulo"], 16, forte=True)
        figura = f"{brl_curto(real)} de {brl_curto(plan)}" if plan > 0 else brl_curto(real)
        texto(LARGURA - margem, y, figura, 14, TEXTO_SECUNDARIO, alinhar="right")
        if plan > 0:
            _barra(ax, margem, y + 10, largura_barra, 10, TRILHO)
            if real > 0:
                _barra(ax, margem, y + 10, max(largura_barra * fracao, 10), 10, cor)
        texto(margem, y + 36 if plan > 0 else y + 22, estado, 12.5, cor_estado)
        y += passo_com_barra if plan > 0 else passo_sem_barra

    buf = BytesIO()
    fig.savefig(buf, format="png", facecolor=FUNDO)
    return buf.getvalue()
