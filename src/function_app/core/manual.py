"""Manual do bot em carrossel de imagens (/manual).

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
PREFIXO_CALLBACK = "mn"  # callback_data: "mn:<índice do slide>"
LARGURA, ALTURA, DPI, MARGEM = 390.0, 560.0, 133, 24.0

# Blocos: ("p", texto) parágrafo | ("ex", "você escreve", "o bot entende") | ("pt", texto) item com marcador
# | ("cor", "#hex", "título", "descrição") | ("cmd", "/comando", "descrição")
SLIDES: list[dict] = [
    {"kicker": "MANUAL", "titulo": "Seu orçamento\nno Telegram", "blocos": [
        ("p", "Registre gastos e receitas conversando, veja o mês em um cartão e planeje o mês seguinte em segundos."),
        ("pt", "Escreva como falaria: “mercado 87,50”"),
        ("pt", "Mande a foto da nota fiscal"),
        ("pt", "Confirme cada lançamento com um toque"),
        ("pt", "/resumo mostra planejado × realizado"),
        ("pt", "/planejar prepara o mês novo"),
        ("p", "Deslize pelos botões ‹ › abaixo para ver cada parte."),
    ]},
    {"kicker": "1 · REGISTRAR", "titulo": "Escreva do jeito\nque falaria", "blocos": [
        ("ex", "mercado 87,50", "Mercado · variável · hoje"),
        ("ex", "uber 23,50 ontem", "Transporte · variável · ontem"),
        ("ex", "parcela do carro 1150", "Transporte · fixa"),
        ("ex", "conta de luz 142,30", "Contas da casa · variável"),
        ("ex", "recebi o salário 6000", "Receita · Salário · fixa"),
        ("p", "Se faltar algo (como o valor), o bot pergunta em vez de adivinhar."),
    ]},
    {"kicker": "2 · FIXA OU VARIÁVEL", "titulo": "Cada lançamento\ntem a sua natureza", "blocos": [
        ("p", "Fixa: valor previsível que se repete. Aluguel, condomínio, parcela, mensalidade, salário."),
        ("p", "Variável: muda ou é eventual. Mercado, luz, Uber, lazer, freela."),
        ("p", "A mesma categoria pode ter as duas: Transporte fixa (parcela) e Transporte variável (Uber)."),
        ("p", "Categorias: Moradia, Contas da casa, Mercado, Alimentação fora, Transporte, Saúde, Educação, Lazer, "
              "Assinaturas, Compras, Presentes, Outros. Receitas: Salário e Outras receitas."),
    ]},
    {"kicker": "3 · FOTO E CONFIRMAÇÃO", "titulo": "Foto da nota,\nconfirmação num toque", "blocos": [
        ("pt", "Envie a foto do recibo, com ou sem legenda. O bot lê valor, local e data."),
        ("pt", "Todo lançamento chega com os botões Confirmar e Cancelar."),
        ("pt", "Só os confirmados entram no resumo."),
        ("pt", "Fatura de cartão: o bot avisa antes de lançar, para você não contar as compras duas vezes."),
    ]},
    {"kicker": "4 · /planejar", "titulo": "Planeje o mês\nem poucos toques", "blocos": [
        ("p", "Todo mês, porque parcelas terminam e valores mudam. No dia 1, às 8h, o bot lembra você."),
        ("cmd", "/planejar", "mostra o plano do mês anterior"),
        ("cmd", "Copiar tudo", "traz todas as linhas"),
        ("cmd", "Copiar só as fixas", "você define as variáveis"),
        ("cmd", "Começar do zero", "plano em branco"),
        ("p", "Depois, ajuste pelo chat: “mercado variável 1300”, “condomínio 980 fixa”."),
    ]},
    {"kicker": "5 · /resumo", "titulo": "O mês em\num cartão", "blocos": [
        ("p", "O saldo do mês fica em destaque e cada categoria ganha uma barra."),
        ("cor", AZUL, "Azul", "dentro do planejado"),
        ("cor", LARANJA, "Laranja", "variável acima de 80%"),
        ("cor", VERMELHO, "Vermelho", "passou do planejado"),
        ("cor", VERDE, "Verde", "fixa no valor previsto"),
        ("p", "Outro mês: /resumo 2026-11 ou /resumo 11/2026."),
    ]},
    {"kicker": "6 · COMANDOS E DICAS", "titulo": "Tudo à mão", "blocos": [
        ("cmd", "/manual", "este guia (também /start)"),
        ("cmd", "/resumo", "cartão do mês"),
        ("cmd", "/planejar", "planejamento do mês"),
        ("p", "Você também pode perguntar: “quanto gastei com mercado?” ou “quanto sobrou este mês?”."),
        ("p", "Cada pessoa vê só os próprios dados. Não envie senhas nem o número completo do cartão."),
    ]},
]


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

    texto(MARGEM, 48, slide["kicker"], 12, AZUL, forte=True)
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
        elif tipo == "cmd":
            texto(MARGEM, y, bloco[1], 15, AZUL, forte=True)
            y = paragrafo(MARGEM + 156, y, bloco[2], 13.5, TEXTO_SECUNDARIO, util - 156) + 8
    # indicador de página (a cor não é a única pista: também há o número)
    texto(MARGEM, ALTURA - 24, f"{indice + 1} de {len(SLIDES)}", 12, TEXTO_SECUNDARIO)
    for i in range(len(SLIDES)):
        ax.add_patch(Circle((LARGURA - MARGEM - 6 - (len(SLIDES) - 1 - i) * 14, ALTURA - 29), 3.2,
                            color=AZUL if i == indice else TRILHO))
    assert y < ALTURA - 40, f"slide {indice + 1} não cabe na imagem (y={y:.0f})"
    buf = BytesIO()
    fig.savefig(buf, format="png", facecolor=FUNDO)
    return buf.getvalue()


def caminho(indice: int) -> Path:
    return PASTA / f"slide_{indice + 1}.png"


def ler_slide(indice: int) -> bytes:
    return caminho(indice).read_bytes()


def botoes(indice: int) -> list[list[dict]]:
    """‹ 2/7 › ; nas pontas o botão é inerte ('mn:<mesmo índice>' só reenvia o mesmo slide)."""
    n = len(SLIDES)
    anterior, proximo = max(indice - 1, 0), min(indice + 1, n - 1)
    return [[
        {"text": "‹" if indice > 0 else "·", "callback_data": f"{PREFIXO_CALLBACK}:{anterior}"},
        {"text": f"{indice + 1}/{n}", "callback_data": f"{PREFIXO_CALLBACK}:{indice}"},
        {"text": "›" if indice < n - 1 else "·", "callback_data": f"{PREFIXO_CALLBACK}:{proximo}"},
    ]]


def indice_do_callback(data: str) -> int | None:
    _, _, valor = data.partition(":")
    return int(valor) if valor.isdigit() and int(valor) < len(SLIDES) else None
