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
# | ("cor", "#hex", "título", "descrição") | ("cmd", "/comando", "descrição") | ("cat", "Categoria", "exemplos")
SLIDES: list[dict] = [
    {"kicker": "MANUAL", "titulo": "Seu orçamento\nno Telegram", "blocos": [
        ("p", "O caminho é simples: planejar o mês, lançar o que acontece e conferir o resultado."),
        ("pt", "1 · Planejar: quanto você pretende ganhar e gastar"),
        ("pt", "2 · Lançar: escreva, fale ou mande a foto da nota"),
        ("pt", "3 · Conferir: o /resumo compara planejado e realizado"),
        ("p", "Use os botões ‹ › abaixo para avançar. Para voltar aqui, envie /manual."),
    ]},
    {"kicker": "1 · PLANEJAR", "titulo": "Comece pelo plano\ndo mês", "blocos": [
        ("p", "Todo mês, porque parcelas terminam e valores mudam. No dia 1, às 8h, o bot lembra você."),
        ("cmd", "/planejar", "mostra o plano do mês anterior"),
        ("cmd", "Copiar tudo", "traz todas as linhas"),
        ("cmd", "Copiar só as fixas", "você define as variáveis"),
        ("cmd", "Começar do zero", "plano em branco"),
        ("p", "Nada é copiado sem você tocar, e o que você já ajustou nunca é sobrescrito. Outro mês: /planejar 2027-01."),
    ]},
    {"kicker": "1 · PLANEJAR", "titulo": "Defina os valores\nconversando", "blocos": [
        ("p", "Diga o valor previsto de cada item e se é fixo ou variável:"),
        ("ex", "salário 6000 fixa", "Receita planejada · Salário"),
        ("ex", "condomínio 980 fixa", "Despesa planejada · Moradia"),
        ("ex", "mercado 1200 variável", "Despesa planejada · Mercado"),
        ("ex", "transporte fixa 1150 e variável 400", "Duas linhas em Transporte"),
        ("p", "Para ajustar, repita com o novo valor: “mercado variável 1300”."),
    ]},
    {"kicker": "2 · LANÇAR", "titulo": "Escreva do jeito\nque falaria", "blocos": [
        ("ex", "mercado 87,50", "Mercado · variável · hoje"),
        ("ex", "uber 23,50 ontem", "Transporte · variável · ontem"),
        ("ex", "parcela do carro 1150", "Transporte · fixa"),
        ("ex", "conta de luz 142,30", "Contas da casa · variável"),
        ("ex", "recebi o salário 6000", "Receita · Salário · fixa"),
        ("p", "Se faltar algo (como o valor), o bot pergunta em vez de adivinhar."),
    ]},
    {"kicker": "2 · LANÇAR", "titulo": "Fixa ou variável?", "blocos": [
        ("p", "Cada lançamento tem a sua natureza, e é ela que separa o que se repete do que muda."),
        ("p", "Fixa: valor previsível que se repete. Aluguel, condomínio, parcela, mensalidade, plano de saúde, salário."),
        ("p", "Variável: muda ou é eventual. Mercado, luz, Uber, farmácia, lazer, freela."),
        ("p", "A mesma categoria pode ter as duas: Transporte fixa (parcela do carro) e Transporte variável (Uber)."),
        ("p", "O bot decide pelo que você escreveu. Para forçar, diga “fixa” ou “variável” na mensagem."),
    ]},
    {"kicker": "2 · CATEGORIAS (1/3)", "titulo": "Receitas e casa", "blocos": [
        ("cat", "Salário", "salário, 13º, férias, adiantamento, bônus"),
        ("cat", "Outras receitas", "freela, reembolso, venda de algo, rendimentos"),
        ("cat", "Moradia", "aluguel, financiamento do imóvel, condomínio (com a água do rateio), IPTU, reforma"),
        ("cat", "Contas da casa", "luz, gás, internet, telefone e celular"),
        ("cat", "Mercado", "supermercado, feira, padaria, açougue, limpeza"),
    ]},
    {"kicker": "2 · CATEGORIAS (2/3)", "titulo": "Rua e rotina", "blocos": [
        ("cat", "Alimentação fora", "restaurante, bar, iFood, café, lanche no trabalho"),
        ("cat", "Transporte", "combustível, Uber/99, ônibus, estacionamento, pedágio, IPVA, seguro, parcela do carro"),
        ("cat", "Saúde", "farmácia, consulta, exame, plano de saúde, dentista, terapia, academia"),
        ("cat", "Educação", "mensalidade, curso, workshop, livro, material escolar"),
    ]},
    {"kicker": "2 · CATEGORIAS (3/3)", "titulo": "Estilo de vida", "blocos": [
        ("cat", "Lazer", "cinema, show, viagem, passeio, jogos, hobby"),
        ("cat", "Assinaturas", "Netflix, Spotify, iCloud, aplicativos"),
        ("cat", "Compras", "roupa, eletrônicos, utensílios, móveis"),
        ("cat", "Presentes", "presente para outras pessoas, doações, vaquinhas"),
        ("cat", "Outros", "só quando nada acima serve"),
        ("p", "Em dúvida entre duas, o bot escolhe a mais provável e diz qual escolheu."),
    ]},
    {"kicker": "2 · CATEGORIAS", "titulo": "Crie as suas", "blocos": [
        ("cmd", "/categorias", "mostra a sua lista"),
        ("ex", "criar categoria Pets", "Nova categoria, vale para todos os meses"),
        ("ex", "excluir categoria Presentes", "Cartão com Excluir e Manter"),
        ("p", "O histórico não muda: lançamentos antigos mantêm o nome que tinham. Só não dá mais para lançar na categoria excluída."),
        ("p", "“Outros” não pode ser excluída. Ao mudar as categorias, ajuste também o plano do mês."),
    ]},
    {"kicker": "2 · LANÇAR", "titulo": "Foto da nota,\nconfirmação num toque", "blocos": [
        ("pt", "Envie a foto do recibo, com ou sem legenda. O bot lê valor, local e data."),
        ("pt", "Ou grave um áudio de até 1 minuto: o bot mostra o que entendeu e segue como se você tivesse escrito."),
        ("pt", "Todo lançamento chega com os botões Confirmar e Cancelar."),
        ("pt", "Só os confirmados entram no resumo."),
        ("pt", "Fatura de cartão: o bot avisa antes de lançar, para você não contar as compras duas vezes."),
        ("pt", "Transferência entre pessoas: o bot pergunta se é despesa, receita ou se não deve registrar."),
    ]},
    {"kicker": "2 · LANÇAR", "titulo": "Lançou errado?\nCancele", "blocos": [
        ("p", "Peça pelo chat, do jeito que falaria. O bot procura o lançamento e mostra um cartão para você decidir:"),
        ("ex", "o que lancei hoje?", "Lista os lançamentos do dia"),
        ("ex", "cancela o mercado de 87,50", "Cartão com Cancelar lançamento e Manter"),
        ("ex", "lancei o uber errado, apaga", "Se houver dúvida, ele pergunta qual"),
        ("p", "Nada é cancelado sem o seu toque no botão. Para corrigir um valor: cancele o antigo e lance o certo."),
    ]},
    {"kicker": "3 · CONFERIR", "titulo": "O mês em\num cartão", "blocos": [
        ("p", "O /resumo mostra o saldo atual em destaque, a projeção até o fim do mês e uma barra por categoria."),
        ("cor", AZUL, "Azul", "dentro do planejado"),
        ("cor", LARANJA, "Laranja", "variável acima de 80%"),
        ("cor", VERMELHO, "Vermelho", "passou do planejado"),
        ("cor", VERDE, "Verde", "fixa no valor previsto"),
        ("p", "Projeção = saldo atual + o que falta entrar − o que falta sair do plano. Só aparece no mês atual e nos futuros."),
        ("p", "Categorias sem lançamento ficam numa linha só. Toque em Ver detalhes para ver todas. Outro mês: /resumo 2026-11."),
    ]},
    {"kicker": "RESUMÃO", "titulo": "A rotina do mês\nem um minuto", "blocos": [
        ("cat", "Dia 1 · Planejar", "/planejar, copie o mês anterior e ajuste: “mercado variável 1300”"),
        ("cat", "No dia a dia · Lançar", "escreva “mercado 87,50”, fale num áudio ou mande a foto e toque em Confirmar"),
        ("cat", "Quando quiser · Conferir", "/resumo mostra o saldo e uma barra por categoria"),
        ("cat", "Fixa ou variável", "fixa se repete todo mês; variável muda. Diga na mensagem para forçar"),
        ("cat", "Verde, azul, laranja, vermelho", "em dia, dentro do plano, perto do limite, estourou"),
        ("p", "Dúvida? /manual abre este guia de novo."),
    ]},
    {"kicker": "DICAS", "titulo": "Tudo à mão", "blocos": [
        ("cmd", "/manual", "este guia (também /start)"),
        ("cmd", "/planejar", "planejamento do mês"),
        ("cmd", "/resumo", "cartão do mês"),
        ("cmd", "/categorias", "ver, criar ou excluir"),
        ("p", "Também dá para perguntar: “quanto gastei com mercado?” ou “quanto sobrou este mês?”."),
        ("p", "Esqueceu de confirmar? O lançamento fica pendente e não entra no resumo. Lançou errado? Peça: “cancela o mercado de 87,50”."),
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
        elif tipo == "cat":
            texto(MARGEM, y, bloco[1], 15, forte=True)
            y = paragrafo(MARGEM, y + 20, bloco[2], 13.5, TEXTO_SECUNDARIO, util, entrelinha=1.35) + 10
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
