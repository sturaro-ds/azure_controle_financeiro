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
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.image import imread
from matplotlib.font_manager import FontProperties
from matplotlib.patches import FancyBboxPatch

from .models import Natureza, Tipo, formatar_brl

MAX_LINHAS = 7  # o Telegram reduz fotos acima de 1280 px de lado; 7 linhas + 2 títulos de grupo cabem sem reduzir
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
_MASCOTE = Path(__file__).parent / "assets" / "stu.png"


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
    """Linhas ordenadas por valor, no máximo MAX_LINHAS. O que não cabe vira "Demais categorias (n)" dentro do grupo
    (fixas ou variáveis) de onde veio; uma categoria sozinha nunca é escondida atrás desse rótulo."""
    linhas = [
        dict(c) for c in resumo["categorias"]
        if c["tipo"] == Tipo.DESPESA and (c["planejado_centavos"] > 0 or c["realizado_centavos"] > 0)
    ]
    for c in linhas:
        c["rotulo"] = c["categoria"]
    linhas.sort(key=lambda c: max(c["realizado_centavos"], c["planejado_centavos"]), reverse=True)
    if len(linhas) <= MAX_LINHAS:
        return linhas
    for individuais in range(MAX_LINHAS, 0, -1):  # abre espaço para os "Demais" caberem no limite
        resto = linhas[individuais:]
        grupos = [[c for c in resto if c["natureza"] == nat] for nat in (Natureza.FIXA, Natureza.VARIAVEL)]
        if individuais + sum(1 for g in grupos if len(g) > 1) + sum(len(g) for g in grupos if len(g) == 1) <= MAX_LINHAS:
            break
    saida = linhas[:individuais]
    for nat, grupo in zip((Natureza.FIXA, Natureza.VARIAVEL), grupos):
        if len(grupo) == 1:
            saida.append(grupo[0])
        elif grupo:
            saida.append({
                "rotulo": f"Demais categorias ({len(grupo)})", "natureza": nat, "tipo": Tipo.DESPESA,
                "planejado_centavos": sum(c["planejado_centavos"] for c in grupo),
                "realizado_centavos": sum(c["realizado_centavos"] for c in grupo),
            })
    return saida


@lru_cache(maxsize=1)
def _mascote():
    return imread(_MASCOTE) if _MASCOTE.exists() else None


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


def gerar_png_despesas(resumo: dict, titulo: str, nome: str = "", projecao: dict | None = None) -> bytes | None:
    """Cartão do mês. Devolve None quando não há despesas (planejadas ou realizadas) para listar."""
    linhas = _linhas_de_despesa(resumo)
    if not linhas:
        return None

    grupos = [(nat, [c for c in linhas if c["natureza"] == nat]) for nat in (Natureza.FIXA, Natureza.VARIAVEL)]
    grupos = [(nat, cs) for nat, cs in grupos if cs]
    margem = 26.0
    passo_com_barra, passo_sem_barra, passo_grupo = 54.0, 40.0, 34.0
    extra = 36.0 if projecao else 0.0  # espaço da linha "Projeção até o fim do mês" e da sua legenda
    topo_resumo = 158.0 + extra  # linhas Receitas / Despesas
    altura = (topo_resumo + 24 + (28 if len(grupos) > 1 else 0) + passo_grupo * len(grupos) + 10 * len(grupos)
              + sum(passo_com_barra if c["planejado_centavos"] > 0 else passo_sem_barra for c in linhas) + 14)
    fig = Figure(figsize=(LARGURA / 72, altura / 72), dpi=DPI, facecolor=FUNDO)
    renderer = FigureCanvasAgg(fig).get_renderer()
    ax = fig.add_axes((0, 0, 1, 1))
    ax.axis("off")

    def texto(x, y, s, tam, cor=TEXTO, forte=False, alinhar="left"):
        # parse_math=False: o "$" de "R$" não pode virar fórmula do matplotlib
        return ax.text(x, y, s, fontproperties=_fonte(tam, forte), color=cor, ha=alinhar, va="baseline", parse_math=False)

    def valores(x_dir, y, real, plano, tam=14, tam_real=None):
        """'R$ 800' em destaque + ' de R$ 1.500' em cinza, alinhados à direita (o dado em primeiro plano)."""
        if plano is None:
            texto(x_dir, y, brl_curto(real), tam_real or tam, TEXTO, forte=True, alinhar="right")
            return
        t = texto(x_dir, y, f" de {brl_curto(plano)}", tam, TEXTO_SECUNDARIO, alinhar="right")
        largura_pt = t.get_window_extent(renderer).width * 72 / DPI
        texto(x_dir - largura_pt, y, brl_curto(real), tam_real or tam, TEXTO, forte=True, alinhar="right")

    rec, desp = resumo["receitas"], resumo["despesas"]
    saldo = rec["realizado"] - desp["realizado"]

    # --- cabeçalho: mês à esquerda; à direita o mascote em destaque com o nome embaixo
    texto(margem, 40, titulo, 15, TEXTO_SECUNDARIO, forte=True)
    mascote = _mascote()
    d, topo_mascote = 76.0, 18.0
    x_centro = LARGURA - margem - d / 2
    if mascote is not None:
        ax.imshow(mascote, extent=(x_centro - d / 2, x_centro + d / 2, topo_mascote + d, topo_mascote), aspect="auto",
                  zorder=3, interpolation="antialiased")
    if nome:
        nome = nome if len(nome) <= 14 else nome[:13] + "…"  # o nome fica embaixo do mascote, sem invadir o saldo
        t = texto(x_centro, topo_mascote + d + 20, nome, 15, TEXTO, forte=True, alinhar="center")
        largura_pt = t.get_window_extent(renderer).width * 72 / DPI
        if x_centro + largura_pt / 2 > LARGURA - margem:  # nome comprido: encosta na margem direita
            t.set_x(LARGURA - margem - largura_pt / 2)
    sinal = "-" if saldo < 0 else ""
    texto(margem, 96, f"{sinal}{brl_curto(abs(saldo))}", 46, VERMELHO if saldo < 0 else TEXTO, forte=True)
    texto(margem, 119, "saldo atual (receitas − despesas realizadas)", 12.5, TEXTO_SECUNDARIO)
    if projecao:
        proj = projecao["saldo_projetado"]
        texto(margem, 145, "Projeção até o fim do mês", 14, TEXTO_SECUNDARIO, forte=True)
        texto(LARGURA - margem, 145, f"{'-' if proj < 0 else ''}{brl_curto(abs(proj))}", 18,
              VERMELHO if proj < 0 else TEXTO, forte=True, alinhar="right")
        texto(margem, 162, f"falta entrar {brl_curto(projecao['falta_entrar'])} · falta sair {brl_curto(projecao['falta_sair'])}",
              11.5, TEXTO_SECUNDARIO)
    ax.plot([margem, LARGURA - margem], [138 + extra, 138 + extra], color=LINHA, linewidth=0.6)

    # --- totais: receitas e despesas no mesmo formato "realizado de plano"
    y = topo_resumo
    texto(margem, y, "Receitas", 14, TEXTO_SECUNDARIO, forte=True)
    valores(LARGURA - margem, y, rec["realizado"], rec["planejado"] or None)
    if len(grupos) > 1:
        y += 28
        texto(margem, y, "Despesas", 14, TEXTO_SECUNDARIO, forte=True)
        valores(LARGURA - margem, y, desp["realizado"], desp["planejado"] or None)

    # --- um bloco para fixas e outro para variáveis, cada um com as suas categorias
    largura_barra = LARGURA - 2 * margem
    totais = {Natureza.FIXA: resumo["despesas_fixas"], Natureza.VARIAVEL: resumo["despesas_variaveis"]}
    y += 14
    for nat, cs in grupos:
        y += 12
        ax.plot([margem, LARGURA - margem], [y, y], color=LINHA, linewidth=0.6)
        y += passo_grupo - 8
        texto(margem, y, NOME_PLURAL[nat].capitalize(), 18, forte=True)
        t = totais[nat]
        valores(LARGURA - margem, y, t["realizado"], t["planejado"] or None, tam=13.5)
        y += 28
        for c in cs:
            plan, real = c["planejado_centavos"], c["realizado_centavos"]
            fracao, cor, estado, cor_estado = _estado(plan, real, c.get("natureza"))
            texto(margem, y, c["rotulo"], 15)
            valores(LARGURA - margem, y, real, plan if plan > 0 else None, tam=14)
            if plan > 0:
                _barra(ax, margem, y + 9, largura_barra, 8, TRILHO)
                if real > 0:
                    _barra(ax, margem, y + 9, max(largura_barra * fracao, 8), 8, cor)
            texto(margem, y + 29 if plan > 0 else y + 18, estado, 12, cor_estado)
            y += passo_com_barra if plan > 0 else passo_sem_barra
        y -= 14

    ax.set_xlim(0, LARGURA)
    ax.set_ylim(altura, 0)
    buf = BytesIO()
    fig.savefig(buf, format="png", facecolor=FUNDO)
    return buf.getvalue()
