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

MAX_LINHAS = 6  # o Telegram reduz fotos acima de 1280 px de lado; 6 linhas + 2 títulos de grupo cabem sem reduzir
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

NOME_PLURAL = {Natureza.FIXA: "fixas", Natureza.VARIAVEL: "variáveis"}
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
    """Linhas ordenadas por valor, no máximo MAX_LINHAS; o excedente vira "Outras fixas/variáveis (n)"."""
    linhas = [
        dict(c) for c in resumo["categorias"]
        if c["tipo"] == Tipo.DESPESA and (c["planejado_centavos"] > 0 or c["realizado_centavos"] > 0)
    ]
    for c in linhas:
        c["rotulo"] = c["categoria"]
    linhas.sort(key=lambda c: max(c["realizado_centavos"], c["planejado_centavos"]), reverse=True)
    if len(linhas) <= MAX_LINHAS:
        return linhas
    for individuais in range(MAX_LINHAS, 0, -1):  # abre espaço para os grupos "Outras" caberem no limite
        resto = linhas[individuais:]
        naturezas = {c["natureza"] for c in resto}
        if individuais + len(naturezas) <= MAX_LINHAS:
            break
    saida = linhas[:individuais]
    for nat in (Natureza.FIXA, Natureza.VARIAVEL):
        grupo = [c for c in resto if c["natureza"] == nat]
        if grupo:
            saida.append({
                "rotulo": f"Outras {NOME_PLURAL[nat]} ({len(grupo)})", "natureza": nat, "tipo": Tipo.DESPESA,
                "planejado_centavos": sum(c["planejado_centavos"] for c in grupo),
                "realizado_centavos": sum(c["realizado_centavos"] for c in grupo),
            })
    return saida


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


def gerar_png_despesas(resumo: dict, titulo: str, nome: str = "") -> bytes | None:
    """Cartão do mês. Devolve None quando não há despesas (planejadas ou realizadas) para listar."""
    linhas = _linhas_de_despesa(resumo)
    if not linhas:
        return None

    grupos = [(nat, [c for c in linhas if c["natureza"] == nat]) for nat in (Natureza.FIXA, Natureza.VARIAVEL)]
    grupos = [(nat, cs) for nat, cs in grupos if cs]
    margem, topo_lista = 26.0, 192.0
    passo_com_barra, passo_sem_barra, passo_grupo = 64.0, 48.0, 34.0
    altura = (topo_lista - (0 if len(grupos) > 1 else 16) + passo_grupo * len(grupos) + 20
              + sum(passo_com_barra if c["planejado_centavos"] > 0 else passo_sem_barra for c in linhas) + 4 + 8 * len(grupos))
    fig = Figure(figsize=(LARGURA / 72, altura / 72), dpi=DPI, facecolor=FUNDO)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, LARGURA)
    ax.set_ylim(altura, 0)
    ax.axis("off")

    def texto(x, y, s, tam, cor=TEXTO, forte=False, alinhar="left"):
        # parse_math=False: o "$" de "R$" não pode virar fórmula do matplotlib
        ax.text(x, y, s, fontproperties=_fonte(tam, forte), color=cor, ha=alinhar, va="baseline", parse_math=False)

    rec, desp = resumo["receitas"], resumo["despesas"]
    saldo = rec["realizado"] - desp["realizado"]

    # --- cabeçalho: mês à esquerda, nome do usuário à direita, número em destaque, contexto
    texto(margem, 38, titulo, 15, TEXTO_SECUNDARIO, forte=True)
    if nome:
        texto(LARGURA - margem, 38, nome, 15, TEXTO, forte=True, alinhar="right")
    sinal = "-" if saldo < 0 else ""
    texto(margem, 92, f"{sinal}{brl_curto(abs(saldo))}", 46, VERMELHO if saldo < 0 else TEXTO, forte=True)
    texto(margem, 116, "saldo do mês (receitas − despesas)", 12.5, TEXTO_SECUNDARIO)
    texto(margem, 146, f"Receitas {brl_curto(rec['realizado'])} · plano {brl_curto(rec['planejado'])}", 13.5, TEXTO_SECUNDARIO)
    ax.plot([margem, LARGURA - margem], [162, 162], color=LINHA, linewidth=0.6)

    # --- despesas: total, depois um bloco para fixas e outro para variáveis, cada um com suas categorias
    if len(grupos) > 1:  # com um bloco só, o total dele já é o total das despesas
        texto(margem, topo_lista - 10, "Despesas", 13, TEXTO_SECUNDARIO, forte=True)
        texto(LARGURA - margem, topo_lista - 10, f"{brl_curto(desp['realizado'])} · plano {brl_curto(desp['planejado'])}",
              13, TEXTO_SECUNDARIO, alinhar="right")
    largura_barra = LARGURA - 2 * margem
    totais = {Natureza.FIXA: resumo["despesas_fixas"], Natureza.VARIAVEL: resumo["despesas_variaveis"]}
    y = topo_lista if len(grupos) > 1 else topo_lista - 16
    for nat, cs in grupos:
        y += passo_grupo
        if len(grupos) > 1:
            ax.plot([margem, LARGURA - margem], [y - 22, y - 22], color=LINHA, linewidth=0.6)
        texto(margem, y, NOME_PLURAL[nat].capitalize(), 17, forte=True)
        t = totais[nat]
        texto(LARGURA - margem, y, f"{brl_curto(t['realizado'])} · plano {brl_curto(t['planejado'])}", 13, TEXTO_SECUNDARIO,
              alinhar="right")
        y += 28
        for c in cs:
            plan, real = c["planejado_centavos"], c["realizado_centavos"]
            fracao, cor, estado, cor_estado = _estado(plan, real, c.get("natureza"))
            texto(margem, y, c["rotulo"], 15, forte=False)
            figura = f"{brl_curto(real)} de {brl_curto(plan)}" if plan > 0 else brl_curto(real)
            texto(LARGURA - margem, y, figura, 14, TEXTO_SECUNDARIO, alinhar="right")
            if plan > 0:
                _barra(ax, margem, y + 10, largura_barra, 10, TRILHO)
                if real > 0:
                    _barra(ax, margem, y + 10, max(largura_barra * fracao, 10), 10, cor)
            texto(margem, y + 36 if plan > 0 else y + 22, estado, 12.5, cor_estado)
            y += passo_com_barra if plan > 0 else passo_sem_barra
        y -= 8

    buf = BytesIO()
    fig.savefig(buf, format="png", facecolor=FUNDO)
    return buf.getvalue()
