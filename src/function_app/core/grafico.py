"""Cartão de resumo do mês como imagem PNG: número em destaque + lista de medidores por categoria.

Decisões de design (HIG da Apple, "Charting data", e a skill de dataviz):
- O dado é o elemento mais proeminente; rótulos e eixos só dão contexto. Sem eixos, sem grade, sem legenda:
  cada medidor tem o nome, os valores e o estado escritos ao lado (a cor nunca é a única pista).
- Várias razões, cada uma contra o seu limite = lista de medidores, com a barra embaixo do nome (tela de celular).
- A cor do preenchimento carrega a gravidade: azul (ok) -> laranja (perto do limite) -> vermelho (estourou).
- Um único número em destaque (saldo atual); a projeção vem logo abaixo, numa pílula.
- Seções em painéis (superfície um pouco mais clara), não em linhas; só fala quem tem o que dizer: categorias sem
  lançamento se recolhem numa linha só, e o cartão completo fica no botão "Ver detalhes".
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

MAX_LINHAS = 6  # linhas individuais no cartão do /resumo (as demais viram "Demais categorias"); o resto está em "Ver detalhes"
ALTURA_MAX = 690.0  # pontos: o Telegram reduz fotos acima de 1280 px de lado (690 pt x 133/72 = 1274 px)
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
PAINEL = "#2a2a2c"  # superfície das seções, um degrau acima do fundo
TRILHO_PAINEL = "#3d3d40"  # trilho das barras dentro dos painéis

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



MARGEM, PAD = 22.0, 16.0  # margem externa do cartão e respiro dentro de cada painel
GAP = 14.0  # espaço entre painéis
PASSO_BARRA, PASSO_SEM_BARRA, PASSO_RECOLHIDA = 54.0, 40.0, 46.0
CABECALHO_PAINEL, RODAPE_PAINEL = 46.0, 2.0
NATUREZAS = (Natureza.FIXA, Natureza.VARIAVEL)


def _gravidade(c: dict) -> int:
    """0 = estourou, 1 = perto do limite (variável >= 80%), 2 = o resto. Quem pede atenção vem primeiro."""
    plan, real = c["planejado_centavos"], c["realizado_centavos"]
    if plan > 0 and real > plan:
        return 0
    if plan > 0 and c["natureza"] == Natureza.VARIAVEL and real / plan >= LIMITE_ATENCAO:
        return 1
    return 2


def _despesas(resumo: dict) -> list[dict]:
    linhas = [
        dict(c) for c in resumo["categorias"]
        if c["tipo"] == Tipo.DESPESA and (c["planejado_centavos"] > 0 or c["realizado_centavos"] > 0)
    ]
    for c in linhas:
        c["rotulo"] = c["categoria"]
    linhas.sort(key=lambda c: (_gravidade(c), -max(c["realizado_centavos"], c["planejado_centavos"])))
    return linhas


def _por_natureza(linhas: list[dict], max_visiveis: int | None, recolher: bool) -> dict[Natureza, list[dict]]:
    """Distribui as linhas em Fixas e Variáveis.

    recolher: categoria com plano e nenhum lançamento vira uma linha só por grupo ("Sem lançamentos: ..."), em vez de
    uma barra vazia por categoria. max_visiveis: o que passa do limite vira "Demais categorias (n)" no próprio grupo
    (uma categoria sozinha nunca se esconde atrás desse rótulo).
    """
    vazias = [c for c in linhas if c["realizado_centavos"] == 0] if recolher else []
    visiveis = [c for c in linhas if c not in vazias]
    excedentes = visiveis[max_visiveis:] if max_visiveis is not None else []
    visiveis = visiveis[:max_visiveis] if max_visiveis is not None else visiveis
    saida: dict[Natureza, list[dict]] = {nat: [c for c in visiveis if c["natureza"] == nat] for nat in NATUREZAS}
    for nat in NATUREZAS:
        resto = [c for c in excedentes if c["natureza"] == nat]
        if len(resto) == 1:
            saida[nat].append(resto[0])
        elif resto:
            saida[nat].append({
                "rotulo": f"Demais categorias ({len(resto)})", "natureza": nat, "tipo": Tipo.DESPESA,
                "planejado_centavos": sum(c["planejado_centavos"] for c in resto),
                "realizado_centavos": sum(c["realizado_centavos"] for c in resto),
            })
        sem = [c for c in vazias if c["natureza"] == nat]
        if len(sem) == 1:
            saida[nat].append(sem[0])
        elif sem:
            nomes = ", ".join(c["categoria"] for c in sem[:3]) + (f" +{len(sem) - 3}" if len(sem) > 3 else "")
            saida[nat].append({
                "recolhida": True, "rotulo": f"Sem lançamentos ({len(sem)})", "nomes": nomes,
                "natureza": nat, "tipo": Tipo.DESPESA,
                "planejado_centavos": sum(c["planejado_centavos"] for c in sem), "realizado_centavos": 0,
            })
    return saida


def _passo(c: dict) -> float:
    if c.get("recolhida"):
        return PASSO_RECOLHIDA
    return PASSO_BARRA if c["planejado_centavos"] > 0 else PASSO_SEM_BARRA


def _altura_painel(linhas: list[dict]) -> float:
    return CABECALHO_PAINEL + sum(_passo(c) for c in linhas) + RODAPE_PAINEL


def _estado_receita(planejado: int, realizado: int) -> tuple[float, str, str, str]:
    """Receita: chegar ao plano é bom, então nunca fica vermelha."""
    if planejado <= 0:
        return 0.0, TRILHO_PAINEL, "Sem orçamento definido", TEXTO_SECUNDARIO
    uso = realizado / planejado
    if uso >= 1:
        extra = f" · acima em {brl_curto(realizado - planejado)}" if uso > 1 else ""
        return 1.0, VERDE, f"Recebido{extra}", VERDE
    return uso, AZUL, f"{round(uso * 100)}% recebido · faltam {brl_curto(planejado - realizado)}", TEXTO_SECUNDARIO


class _Pintor:
    """Desenha o cartão: guarda a figura e os atalhos de texto, painel, barra e valores."""

    def __init__(self, altura: float):
        self.altura = altura
        self.fig = Figure(figsize=(LARGURA / 72, altura / 72), dpi=DPI, facecolor=FUNDO)
        self.renderer = FigureCanvasAgg(self.fig).get_renderer()
        self.ax = self.fig.add_axes((0, 0, 1, 1))
        self.ax.axis("off")
        self.ax.set_xlim(0, LARGURA)
        self.ax.set_ylim(altura, 0)

    def texto(self, x, y, s, tam, cor=TEXTO, forte=False, alinhar="left"):
        # parse_math=False: o "$" de "R$" não pode virar fórmula do matplotlib
        return self.ax.text(x, y, s, fontproperties=_fonte(tam, forte), color=cor, ha=alinhar, va="baseline",
                            parse_math=False, zorder=3)

    def largura(self, t) -> float:
        return t.get_window_extent(self.renderer).width * 72 / DPI

    def valores(self, x_dir, y, real, plano, tam=14, tam_real=None):
        """'R$ 800' em destaque + ' de R$ 1.500' em cinza, alinhados à direita (o dado em primeiro plano)."""
        if plano is None:
            self.texto(x_dir, y, brl_curto(real), tam_real or tam, TEXTO, forte=True, alinhar="right")
            return
        t = self.texto(x_dir, y, f" de {brl_curto(plano)}", tam, TEXTO_SECUNDARIO, alinhar="right")
        self.texto(x_dir - self.largura(t), y, brl_curto(real), tam_real or tam, TEXTO, forte=True, alinhar="right")

    def caixa(self, x, y, largura, altura, cor=PAINEL, raio=14):
        self.ax.add_patch(FancyBboxPatch((x, y), largura, altura, boxstyle=f"round,pad=0,rounding_size={raio}",
                                         facecolor=cor, edgecolor="none", zorder=1))

    def barra(self, x, y, largura, altura, cor):
        self.ax.add_patch(FancyBboxPatch((x, y), largura, altura, boxstyle=f"round,pad=0,rounding_size={altura / 2}",
                                         facecolor=cor, edgecolor="none", zorder=2))

    def painel(self, y, titulo, total_real, total_plano, linhas, receita=False) -> float:
        """Painel com título, total e uma linha por categoria. Devolve o y logo abaixo do painel."""
        altura = _altura_painel(linhas)
        x0, x1 = MARGEM, LARGURA - MARGEM
        self.caixa(x0, y, x1 - x0, altura)
        xi, xf = x0 + PAD, x1 - PAD
        base = y + 30
        self.texto(xi, base, titulo, 18, forte=True)
        self.valores(xf, base, total_real, total_plano or None, tam=13.5)
        yy = y + CABECALHO_PAINEL + 12
        for c in linhas:
            plan, real = c["planejado_centavos"], c["realizado_centavos"]
            if c.get("recolhida"):
                self.texto(xi, yy, c["rotulo"], 14, TEXTO_SECUNDARIO)
                self.texto(xf, yy, f"{brl_curto(plan)} planejado", 13, TEXTO_SECUNDARIO, alinhar="right")
                t = self.texto(xi, yy + 17, c["nomes"], 12, TEXTO_SECUNDARIO)
                while len(t.get_text()) > 8 and self.largura(t) > xf - xi:
                    t.set_text(t.get_text()[:-4].rstrip(", ") + "…")  # nomes longos: corta com reticências
                yy += PASSO_RECOLHIDA
                continue
            fracao, cor, estado, cor_estado = _estado_receita(plan, real) if receita else _estado(plan, real, c.get('natureza'))
            self.texto(xi, yy, c["rotulo"], 15)
            self.valores(xf, yy, real, plan if plan > 0 else None, tam=14)
            if plan > 0:
                self.barra(xi, yy + 9, xf - xi, 8, TRILHO_PAINEL)
                if real > 0:
                    self.barra(xi, yy + 9, max((xf - xi) * fracao, 8), 8, cor)
            self.texto(xi, yy + 29 if plan > 0 else yy + 18, estado, 12, cor_estado)
            yy += _passo(c)
        return y + altura + GAP

    def png(self) -> bytes:
        buf = BytesIO()
        self.fig.savefig(buf, format="png", facecolor=FUNDO)
        return buf.getvalue()


def gerar_png_despesas(resumo: dict, titulo: str, nome: str = "", projecao: dict | None = None) -> bytes | None:
    """Cartão do /resumo (camada 1). Devolve None quando não há despesas (planejadas ou realizadas) para listar."""
    linhas = _despesas(resumo)
    if not linhas:
        return None

    topo = 164.0 if projecao else 130.0
    rodape = 34.0 if projecao else 8.0
    tiles = 74.0

    def montar(max_visiveis: int) -> dict[Natureza, list[dict]]:
        grupos = _por_natureza(linhas, max_visiveis, recolher=True)
        return {nat: cs for nat, cs in grupos.items() if cs}

    max_visiveis = MAX_LINHAS
    while True:  # reduz as linhas individuais até a imagem caber no limite do Telegram
        grupos = montar(max_visiveis)
        altura = topo + 16 + tiles + GAP + sum(_altura_painel(cs) + GAP for cs in grupos.values()) - GAP + 16 + rodape
        if altura <= ALTURA_MAX or max_visiveis <= 2:
            break
        max_visiveis -= 1

    p = _Pintor(altura)
    rec, desp = resumo["receitas"], resumo["despesas"]
    saldo = rec["realizado"] - desp["realizado"]
    x0, x1 = MARGEM, LARGURA - MARGEM

    # --- cabeçalho: mês, saldo atual em destaque, mascote com o nome embaixo
    p.texto(x0, 40, titulo, 15, TEXTO_SECUNDARIO, forte=True)
    mascote = _mascote()
    d, topo_mascote = 76.0, 18.0
    x_centro = LARGURA - x0 - d / 2
    if mascote is not None:
        p.ax.imshow(mascote, extent=(x_centro - d / 2, x_centro + d / 2, topo_mascote + d, topo_mascote), aspect="auto",
                    zorder=3, interpolation="antialiased")
        p.ax.set_xlim(0, LARGURA)
        p.ax.set_ylim(altura, 0)
    if nome:
        nome = nome if len(nome) <= 14 else nome[:13] + "…"
        t = p.texto(x_centro, topo_mascote + d + 20, nome, 15, TEXTO, forte=True, alinhar="center")
        if x_centro + p.largura(t) / 2 > LARGURA - x0:
            t.set_x(LARGURA - x0 - p.largura(t) / 2)
    sinal = "-" if saldo < 0 else ""
    p.texto(x0, 96, f"{sinal}{brl_curto(abs(saldo))}", 46, VERMELHO if saldo < 0 else TEXTO, forte=True)
    p.texto(x0, 119, "saldo atual (receitas − despesas realizadas)", 12.5, TEXTO_SECUNDARIO)
    if projecao:  # pílula: o segundo número do cartão, sem competir com o saldo
        proj = projecao["saldo_projetado"]
        rotulo = p.texto(x0 + 14, 152, "Projeção até o fim do mês", 13, TEXTO_SECUNDARIO)
        valor = p.texto(x0 + 14 + p.largura(rotulo) + 10, 152, f"{'-' if proj < 0 else ''}{brl_curto(abs(proj))}", 15,
                        VERMELHO if proj < 0 else TEXTO, forte=True)
        p.caixa(x0, 133, 14 + p.largura(rotulo) + 10 + p.largura(valor) + 14, 29, PAINEL, raio=14.5)

    # --- entrou / saiu: dois blocos lado a lado
    y = topo + 16
    largura_bloco = (x1 - x0 - 10) / 2
    for i, (rotulo, v) in enumerate((("Receitas", rec), ("Despesas", desp))):
        xb = x0 + i * (largura_bloco + 10)
        p.caixa(xb, y, largura_bloco, tiles)
        p.texto(xb + PAD, y + 24, rotulo, 12.5, TEXTO_SECUNDARIO, forte=True)
        p.texto(xb + PAD, y + 49, brl_curto(v["realizado"]), 19, TEXTO, forte=True)
        if v["planejado"]:
            p.texto(xb + PAD, y + 66, f"de {brl_curto(v['planejado'])} planejado", 11.5, TEXTO_SECUNDARIO)
    y += tiles + GAP

    # --- um painel para fixas e outro para variáveis
    totais = {Natureza.FIXA: resumo["despesas_fixas"], Natureza.VARIAVEL: resumo["despesas_variaveis"]}
    for nat, cs in grupos.items():
        y = p.painel(y, NOME_PLURAL[nat].capitalize(), totais[nat]["realizado"], totais[nat]["planejado"], cs)

    if projecao:
        p.texto(x0, altura - 14,
                f"Projeção = saldo atual + falta entrar ({brl_curto(projecao['falta_entrar'])}) "
                f"− falta sair ({brl_curto(projecao['falta_sair'])})", 11, TEXTO_SECUNDARIO)
    return p.png()


def gerar_pngs_detalhes(resumo: dict, titulo: str, nome: str = "") -> list[bytes]:
    """Camada 2 ("Ver detalhes"): todas as categorias, sem recolher nada, em quantas imagens forem precisas."""
    blocos: list[tuple[str, int, int, list[dict], bool]] = []  # título, realizado, planejado, linhas, receita?
    receitas = [dict(c, rotulo=c["categoria"]) for c in resumo["categorias"]
                if c["tipo"] == Tipo.RECEITA and (c["planejado_centavos"] > 0 or c["realizado_centavos"] > 0)]
    if receitas:
        receitas.sort(key=lambda c: -max(c["realizado_centavos"], c["planejado_centavos"]))
        blocos.append(("Receitas", resumo["receitas"]["realizado"], resumo["receitas"]["planejado"], receitas, True))
    grupos = _por_natureza(_despesas(resumo), None, recolher=False)
    totais = {Natureza.FIXA: resumo["despesas_fixas"], Natureza.VARIAVEL: resumo["despesas_variaveis"]}
    for nat in NATUREZAS:
        if grupos[nat]:
            blocos.append((f"Despesas {NOME_PLURAL[nat]}", totais[nat]["realizado"], totais[nat]["planejado"], grupos[nat], False))

    topo = 70.0
    paginas: list[list[tuple]] = [[]]
    usado = topo
    for titulo_b, real, plano, linhas, receita in blocos:
        restantes = list(linhas)
        primeira = True
        while restantes:
            cabem: list[dict] = []
            gasto = CABECALHO_PAINEL + RODAPE_PAINEL + GAP
            for c in restantes:
                if usado + gasto + _passo(c) > ALTURA_MAX - 10 and (cabem or paginas[-1]):
                    break
                cabem.append(c)
                gasto += _passo(c)
            # página cheia, ou só uma linha de um painel grande caberia: o painel começa inteiro na página seguinte
            if not cabem or (paginas[-1] and primeira and len(cabem) < min(2, len(restantes))):
                paginas.append([])
                usado = topo
                continue
            rotulo = titulo_b if primeira else f"{titulo_b.removeprefix('Despesas ').capitalize()} (cont.)"
            paginas[-1].append((rotulo, real, plano, cabem, receita))
            usado += gasto
            restantes = restantes[len(cabem):]
            primeira = False
    imagens = []
    for n, pagina in enumerate(paginas, 1):
        altura = topo + sum(_altura_painel(b[3]) + GAP for b in pagina) + 4
        p = _Pintor(altura)
        p.texto(MARGEM, 38, titulo, 15, TEXTO_SECUNDARIO, forte=True)
        p.texto(MARGEM, 62, "Detalhes por categoria" + (f" · {n}/{len(paginas)}" if len(paginas) > 1 else ""), 20, forte=True)
        if nome:
            p.texto(LARGURA - MARGEM, 38, nome if len(nome) <= 14 else nome[:13] + "…", 13, TEXTO_SECUNDARIO, alinhar="right")
        y = topo
        for rotulo, real, plano, linhas, receita in pagina:
            y = p.painel(y, rotulo, real, plano, linhas, receita=receita)
        imagens.append(p.png())
    return imagens
