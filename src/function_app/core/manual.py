"""Manual do bot (/manual): um menu de temas e seções curtas, em imagens.

As imagens são geradas por `scripts/gerar_manual.py` (mesmo visual escuro do /resumo), ficam em `core/manual/`
e vão dentro do pacote da Function: nada de Storage ou link público, e o envio é por upload direto ao Telegram.
O texto de referência completo está em `docs/manual-de-uso.md`; ao mudar um, revise o outro.
"""
import textwrap
from io import BytesIO
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.patches import Circle, FancyBboxPatch

from .grafico import AZUL, FUNDO, LARANJA, TEXTO, TEXTO_SECUNDARIO, TRILHO, VERDE, VERMELHO, _fonte

PASTA = Path(__file__).parent / "manual"
PREFIXO_CALLBACK = "mn"  # callback_data: "mn:<índice do slide>"; o 0 é o menu
LARGURA, ALTURA, DPI, MARGEM = 390.0, 560.0, 133, 24.0

# Blocos: ("p", texto) parágrafo | ("ex", "você escreve", "o bot entende") | ("pt", texto) item com marcador
# | ("cor", "#hex", "título", "descrição") | ("cmd", "/comando", "descrição") | ("cat", "Categoria", "exemplos")
MENU: dict = {"titulo": "O que você\nquer saber?", "blocos": [
    ("p", "Primeira vez? Comece pelo guia de 1 minuto. Depois, abra só o tema de que precisar."),
    ("cmd", "Começar", "o essencial, em 4 telas"),
    ("cmd", "Lançar", "exemplos, voz, foto e cancelar"),
    ("cmd", "Planejar", "o plano do mês"),
    ("cmd", "Resumo", "o cartão do mês e as cores"),
    ("cmd", "Categorias", "as 14 e como criar as suas"),
    ("p", "Atalhos: /planejar · /resumo · /categorias · /manual"),
]}

# Cada seção tem a numeração própria ("2 de 4") e o botão que a abre no menu.
SECOES: list[dict] = [
    {"nome": "Começar", "botao": "▶ Começar em 1 minuto", "slides": [
        {"titulo": "Três passos,\num minuto", "blocos": [
            ("pt", "1 · Planejar: quanto você pretende ganhar e gastar no mês"),
            ("pt", "2 · Lançar: escreva, fale ou mande a foto da nota"),
            ("pt", "3 · Conferir: o /resumo compara planejado e realizado"),
            ("p", "Nada entra sem o seu toque: todo lançamento chega com os botões Confirmar e Cancelar."),
        ]},
        {"titulo": "Lançar é\nconversar", "blocos": [
            ("ex", "mercado 87,50", "Mercado · variável · hoje"),
            ("ex", "uber 23,50 ontem", "Transporte · variável · ontem"),
            ("pt", "Também vale um áudio de até 1 minuto ou a foto da nota."),
            ("p", "Faltou o valor? O bot pergunta em vez de adivinhar. Depois, é só tocar em Confirmar."),
        ]},
        {"titulo": "Planeje\no mês", "blocos": [
            ("cmd", "/planejar", "copia o mês anterior com um toque"),
            ("ex", "mercado 1200 variável", "Despesa planejada · Mercado"),
            ("ex", "salário 6000 fixa", "Receita planejada · Salário"),
            ("p", "Faça no dia 1 (o bot lembra às 8h). Sem plano, o /resumo não tem com o que comparar."),
        ]},
        {"titulo": "Confira e\nexperimente", "blocos": [
            ("cmd", "/resumo", "saldo, projeção e uma barra por categoria"),
            ("p", "Também dá para perguntar: “quanto gastei com mercado?”."),
            ("pt", "Experimente agora: mande “mercado 87,50”."),
            ("p", "Quer ver as cores, as categorias ou como cancelar? Abra um tema no menu."),
        ]},
    ]},
    {"nome": "Lançar", "botao": "Lançar", "slides": [
        {"titulo": "Do jeito que\nvocê falaria", "blocos": [
            ("ex", "uber 23,50 ontem", "Transporte · variável · ontem"),
            ("ex", "parcela do carro 1150", "Transporte · fixa"),
            ("ex", "recebi o salário 6000", "Receita · Salário · fixa"),
            ("p", "Fixa se repete todo mês (aluguel, parcela, salário); variável muda (mercado, luz, Uber)."),
            ("p", "O bot decide pelo que você escreveu. Para forçar, diga “fixa” ou “variável”."),
        ]},
        {"titulo": "Áudio, foto\ne correção", "blocos": [
            ("pt", "Áudio de até 1 minuto: o bot mostra o que entendeu antes de seguir."),
            ("pt", "Foto do recibo, com ou sem legenda: o bot lê valor, local e data."),
            ("pt", "Fatura de cartão ou transferência entre pessoas: o bot avisa ou pergunta antes de lançar."),
            ("ex", "cancela o mercado de 87,50", "Cartão com Cancelar e Manter"),
            ("p", "Nada é cancelado sem o seu toque. Para corrigir um valor, cancele e lance o certo."),
        ]},
    ]},
    {"nome": "Planejar", "botao": "Planejar", "slides": [
        {"titulo": "O plano\ndo mês", "blocos": [
            ("cmd", "/planejar", "mostra o mês anterior para copiar"),
            ("p", "Copiar tudo, só as fixas ou começar do zero. Nada é copiado sem o seu toque."),
            ("ex", "mercado 1200 variável", "Despesa planejada · Mercado"),
            ("ex", "transporte fixa 1150 e variável 400", "Duas linhas em Transporte"),
            ("p", "Para ajustar, repita com o novo valor. Outro mês: /planejar 2027-01."),
        ]},
    ]},
    {"nome": "Resumo", "botao": "Resumo", "slides": [
        {"titulo": "O mês em\num cartão", "blocos": [
            ("p", "O /resumo mostra o saldo atual em destaque, a projeção até o fim do mês e uma barra por categoria."),
            ("cor", AZUL, "Azul", "dentro do planejado"),
            ("cor", LARANJA, "Laranja", "variável acima de 80%"),
            ("cor", VERMELHO, "Vermelho", "passou do planejado"),
            ("cor", VERDE, "Verde", "fixa no valor previsto"),
            ("p", "Projeção = saldo atual + o que falta entrar − o que falta sair do plano."),
            ("p", "Categorias sem lançamento ficam numa linha só; toque em Ver detalhes. Outro mês: /resumo 2026-11."),
        ]},
    ]},
    {"nome": "Categorias", "botao": "Categorias", "slides": [
        {"titulo": "As 14 categorias", "blocos": [
            ("cat", "Receitas", "Salário · Outras receitas"),
            ("cat", "Casa", "Moradia · Contas da casa · Mercado"),
            ("cat", "Rua e rotina", "Alimentação fora · Transporte · Saúde · Educação"),
            ("cat", "Estilo de vida", "Lazer · Assinaturas · Compras · Presentes · Outros"),
            ("cmd", "/categorias", "ver a sua lista"),
            ("ex", "criar categoria Pets", "Vale para todos os meses"),
            ("p", "Em dúvida entre duas, o bot escolhe a mais provável e diz qual. “Outros” não pode ser excluída; o histórico não muda."),
        ]},
    ]},
]

SLIDES: list[dict] = [MENU]
for _secao_def in SECOES:
    _secao_def["inicio"] = len(SLIDES)
    SLIDES.extend(_secao_def["slides"])


def secao_do_slide(indice: int) -> dict | None:
    """Seção a que o slide pertence (None para o menu)."""
    return next((sec for sec in SECOES if sec["inicio"] <= indice < sec["inicio"] + len(sec["slides"])), None)


def _quebrar(texto: str, tamanho: float, largura: float) -> list[str]:
    colunas = max(10, int(largura / (tamanho * 0.50)))  # largura média de um caractere da Inter ~0,50 em
    return textwrap.wrap(texto, colunas) or [""]


def gerar_slide(indice: int) -> bytes:
    slide = SLIDES[indice]
    fig = Figure(figsize=(LARGURA / 72, ALTURA / 72), dpi=DPI, facecolor=FUNDO)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, LARGURA)
    ax.set_ylim(ALTURA, 0)
    ax.axis("off")
    util = LARGURA - 2 * MARGEM

    def texto(x, y, s, tam, cor=TEXTO, forte=False):
        ax.text(x, y, s, fontproperties=_fonte(tam, forte), color=cor, ha="left", va="baseline", parse_math=False)

    def paragrafo(x, y, s, tam, cor, largura, forte=False, entrelinha=1.42) -> float:
        for linha in _quebrar(s, tam, largura):
            texto(x, y, linha, tam, cor, forte)
            y += tam * entrelinha
        return y

    sec = secao_do_slide(indice)
    n, m = (indice - sec["inicio"] + 1, len(sec["slides"])) if sec else (0, 0)
    kicker = "MANUAL" if sec is None else sec["nome"].upper() + (f" · {n} DE {m}" if m > 1 else "")
    texto(MARGEM, 48, kicker, 12, AZUL, forte=True)
    y = 84.0
    for linha in slide["titulo"].split("\n"):
        texto(MARGEM, y, linha, 29, forte=True)
        y += 35
    y += 14
    for bloco in slide["blocos"]:
        tipo = bloco[0]
        if tipo == "p":
            y = paragrafo(MARGEM, y, bloco[1], 14.5, TEXTO_SECUNDARIO, util) + 8
        elif tipo == "pt":
            ax.add_patch(Circle((MARGEM + 3, y - 5), 2.6, color=AZUL))
            y = paragrafo(MARGEM + 16, y, bloco[1], 14.5, TEXTO, util - 16) + 6
        elif tipo == "ex":
            linhas_b = _quebrar(bloco[2], 13, util - 28)
            altura = 40 + 18 * len(linhas_b)
            ax.add_patch(FancyBboxPatch((MARGEM, y - 20), util, altura, boxstyle="round,pad=0,rounding_size=12",
                                        facecolor=TRILHO, edgecolor="none"))
            texto(MARGEM + 14, y + 2, bloco[1], 15, forte=True)
            yy = y + 24
            for linha in linhas_b:
                texto(MARGEM + 14, yy, "→ " + linha if linha is linhas_b[0] else "   " + linha, 13, TEXTO_SECUNDARIO)
                yy += 18
            y += altura + 2
        elif tipo == "cor":
            ax.add_patch(FancyBboxPatch((MARGEM, y - 12), 28, 12, boxstyle="round,pad=0,rounding_size=6",
                                        facecolor=bloco[1], edgecolor="none"))
            texto(MARGEM + 40, y - 1, bloco[2], 15, forte=True)
            texto(MARGEM + 40 + 82, y - 1, bloco[3], 13.5, TEXTO_SECUNDARIO)
            y += 30
        elif tipo == "cat":
            texto(MARGEM, y, bloco[1], 15, forte=True)
            y = paragrafo(MARGEM, y + 20, bloco[2], 13.5, TEXTO_SECUNDARIO, util, entrelinha=1.35) + 10
        elif tipo == "cmd":
            texto(MARGEM, y, bloco[1], 15, AZUL, forte=True)
            y = paragrafo(MARGEM + 156, y, bloco[2], 13.5, TEXTO_SECUNDARIO, util - 156) + 8
    # indicador de página da seção (a cor não é a única pista: também há o número); o menu não tem
    if sec and m > 1:
        texto(MARGEM, ALTURA - 24, f"{n} de {m}", 12, TEXTO_SECUNDARIO)
        for i in range(m):
            ax.add_patch(Circle((LARGURA - MARGEM - 6 - (m - 1 - i) * 14, ALTURA - 29), 3.2,
                                color=AZUL if i == n - 1 else TRILHO))
    assert y < ALTURA - 40, f"slide {indice + 1} não cabe na imagem (y={y:.0f})"
    buf = BytesIO()
    fig.savefig(buf, format="png", facecolor=FUNDO)
    return buf.getvalue()


def caminho(indice: int) -> Path:
    return PASTA / f"slide_{indice + 1}.png"


def ler_slide(indice: int) -> bytes:
    return caminho(indice).read_bytes()


def botoes(indice: int) -> list[list[dict]]:
    """Menu: um botão por seção. Dentro de uma seção: ‹ 2/4 › e ☰ Temas.
    Nas pontas o ‹ › é inerte ('mn:<mesmo índice>' só reenvia o mesmo slide)."""
    if indice == 0:
        itens = [{"text": sec["botao"], "callback_data": f"{PREFIXO_CALLBACK}:{sec['inicio']}"} for sec in SECOES]
        return [itens[:1]] + [itens[i:i + 2] for i in range(1, len(itens), 2)]
    sec = secao_do_slide(indice)
    primeiro, ultimo = sec["inicio"], sec["inicio"] + len(sec["slides"]) - 1
    linhas = []
    if ultimo > primeiro:
        linhas.append([
            {"text": "‹" if indice > primeiro else "·", "callback_data": f"{PREFIXO_CALLBACK}:{max(indice - 1, primeiro)}"},
            {"text": f"{indice - primeiro + 1}/{ultimo - primeiro + 1}", "callback_data": f"{PREFIXO_CALLBACK}:{indice}"},
            {"text": "›" if indice < ultimo else "·", "callback_data": f"{PREFIXO_CALLBACK}:{min(indice + 1, ultimo)}"},
        ])
    linhas.append([{"text": "☰ Temas", "callback_data": f"{PREFIXO_CALLBACK}:0"}])
    return linhas


def boas_vindas(nome: str) -> str:
    """/start: três linhas em texto (lê-se em 5 s); o guia de 1 minuto fica a um toque."""
    return (f"Olá, {nome}! Eu anoto seus gastos e receitas e comparo com o plano do mês.\n\n"
            "Experimente agora: mande “mercado 87,50”.\n\n"
            "Primeira vez por aqui? O guia de 1 minuto mostra o essencial. Para rever depois, envie /manual.")


def botoes_boas_vindas() -> list[list[dict]]:
    primeiro = SECOES[0]
    return [[{"text": primeiro["botao"], "callback_data": f"{PREFIXO_CALLBACK}:{primeiro['inicio']}"}]]


def indice_do_callback(data: str) -> int | None:
    _, _, valor = data.partition(":")
    return int(valor) if valor.isdigit() and int(valor) < len(SLIDES) else None
