"""Tools do agente: schemas (o que o modelo vê) + implementações (o que o código executa).

Conceito-chave (function calling): o modelo só devolve {nome, argumentos JSON}.
Quem executa é `executar_tool`, sempre com o `usuario` decidido pelo código, nunca pelo modelo.

`strict=True` exige que todo campo esteja em `required` e `additionalProperties: false`;
campos opcionais usam tipo ["string", "null"].
"""
import json
from dataclasses import dataclass, field
from datetime import date

from .avisos import avisos_do_lancamento
from .models import (
    Lancamento,
    Natureza,
    Orcamento,
    Status,
    Tipo,
    Usuario,
    formatar_brl,
    para_centavos,
)
from .repository import Repositorio

SCHEMAS: list[dict] = [
    {
        "name": "registrar_lancamento",
        "description": (
            "Registra UMA despesa ou receita como pendente de confirmação do usuário. "
            "Chame uma vez por item quando a mensagem tiver vários lançamentos."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "tipo": {"type": "string", "enum": ["despesa", "receita"]},
                "valor": {"type": "number", "description": "Valor positivo em reais, ex.: 87.5"},
                "data": {"type": "string", "description": "Data no formato AAAA-MM-DD"},
                "categoria": {"type": "string", "description": "Uma das categorias de listar_categorias"},
                "natureza": {
                    "type": "string",
                    "enum": ["fixa", "variavel"],
                    "description": "fixa = recorrente todo mês com valor previsível (aluguel, parcela, mensalidade, assinatura); variavel = o resto",
                },
                "descricao": {"type": "string", "description": "Descrição curta, ex.: 'Mercado Extra'"},
                "origem": {"type": "string", "enum": ["texto", "foto"]},
            },
            "required": ["tipo", "valor", "data", "categoria", "natureza", "descricao", "origem"],
            "additionalProperties": False,
        },
    },
    {
        "name": "consultar_resumo",
        "description": "Planejado x realizado do mês, total ou de uma categoria.",
        "parameters": {
            "type": "object",
            "properties": {
                "mes": {"type": "string", "description": "AAAA-MM"},
                "categoria": {"type": ["string", "null"], "description": "null = todas"},
            },
            "required": ["mes", "categoria"],
            "additionalProperties": False,
        },
    },
    {
        "name": "definir_orcamento",
        "description": "Cria ou altera o valor planejado de uma categoria em um mês.",
        "parameters": {
            "type": "object",
            "properties": {
                "mes": {"type": "string", "description": "AAAA-MM"},
                "categoria": {"type": "string"},
                "tipo": {"type": "string", "enum": ["despesa", "receita"]},
                "natureza": {"type": "string", "enum": ["fixa", "variavel"]},
                "valor": {"type": "number", "description": "Valor planejado em reais"},
            },
            "required": ["mes", "categoria", "tipo", "natureza", "valor"],
            "additionalProperties": False,
        },
    },
    {
        "name": "listar_categorias",
        "description": "Lista as categorias válidas do usuário.",
        "parameters": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
    },
]


@dataclass
class Contexto:
    usuario: Usuario
    repo: Repositorio
    pendentes: list[Lancamento] = field(default_factory=list)  # para os botões de confirmação
    hoje: date | None = None  # data local do usuário (a Function passa a do fuso configurado)
    avisos: dict[str, list[str]] = field(default_factory=dict)  # id do lançamento -> avisos do cartão


def executar_tool(nome: str, argumentos: str, ctx: Contexto) -> dict:
    try:
        args = json.loads(argumentos)
        match nome:
            case "registrar_lancamento":
                return _registrar(args, ctx)
            case "consultar_resumo":
                return _resumo(args, ctx)
            case "definir_orcamento":
                return _definir_orcamento(args, ctx)
            case "listar_categorias":
                return {"categorias": ctx.usuario.categorias}
            case _:
                return {"erro": f"tool desconhecida: {nome}"}
    except Exception as exc:  # o erro volta ao modelo, que pode corrigir os argumentos
        return {"erro": str(exc)}


def _validar_categoria(categoria: str, ctx: Contexto) -> str | None:
    mapa = {c.lower(): c for c in ctx.usuario.categorias}
    return mapa.get(categoria.strip().lower())


def _registrar(args: dict, ctx: Contexto) -> dict:
    categoria = _validar_categoria(args["categoria"], ctx)
    if categoria is None:
        return {"erro": "categoria inválida", "categorias_validas": ctx.usuario.categorias}
    data = date.fromisoformat(args["data"])
    lanc = Lancamento(
        userId=ctx.usuario.userId,
        tipo=Tipo(args["tipo"]),
        valor_centavos=para_centavos(args["valor"]),
        data=data,
        mes=data.strftime("%Y-%m"),
        categoria=categoria,
        natureza=Natureza(args["natureza"]),
        descricao=args["descricao"],
        origem=args["origem"],
        status=Status.PENDENTE,
    )
    existentes = (ctx.repo.lancamentos_do_mes(ctx.usuario.userId, lanc.mes, Status.CONFIRMADO)
                  + ctx.repo.lancamentos_do_mes(ctx.usuario.userId, lanc.mes, Status.PENDENTE))
    ctx.avisos[lanc.id] = avisos_do_lancamento(lanc, existentes, ctx.hoje or date.today())
    ctx.repo.criar_lancamento(lanc)
    ctx.pendentes.append(lanc)
    return {"status": "pendente_confirmacao", "id": lanc.id, "observacao": "O usuário confirmará por botão."}


def _definir_orcamento(args: dict, ctx: Contexto) -> dict:
    categoria = _validar_categoria(args["categoria"], ctx)
    if categoria is None:
        return {"erro": "categoria inválida", "categorias_validas": ctx.usuario.categorias}
    orc = Orcamento(
        id=f"{args['mes']}:{categoria}:{args['natureza']}",
        userId=ctx.usuario.userId,
        mes=args["mes"],
        categoria=categoria,
        tipo=Tipo(args["tipo"]),
        natureza=Natureza(args["natureza"]),
        planejado_centavos=para_centavos(args["valor"]),
    )
    ctx.repo.salvar_orcamento(orc)
    return {
        "status": "ok", "mes": orc.mes, "categoria": categoria, "natureza": orc.natureza.value,
        "planejado": formatar_brl(orc.planejado_centavos),
    }


def calcular_resumo(lancamentos: list[Lancamento], orcamentos: list[Orcamento]) -> dict:
    """Planejado x realizado por categoria. Função pura: reaproveitada pela API do dashboard."""
    linhas: dict[tuple[str, str], dict] = {}
    for o in orcamentos:
        linhas[(o.tipo, o.categoria, o.natureza)] = {
            "tipo": o.tipo, "categoria": o.categoria, "natureza": o.natureza,
            "planejado_centavos": o.planejado_centavos, "realizado_centavos": 0,
        }
    for l in lancamentos:
        linha = linhas.setdefault(
            (l.tipo, l.categoria, l.natureza),
            {"tipo": l.tipo, "categoria": l.categoria, "natureza": l.natureza,
             "planejado_centavos": 0, "realizado_centavos": 0},
        )
        linha["realizado_centavos"] += l.valor_centavos
    itens = sorted(linhas.values(), key=lambda x: (x["tipo"], x["categoria"], x["natureza"]))
    for i in itens:
        i["saldo_centavos"] = i["planejado_centavos"] - i["realizado_centavos"]

    def total(tipo: Tipo, campo: str, natureza: Natureza | None = None) -> int:
        return sum(i[campo] for i in itens if i["tipo"] == tipo and (natureza is None or i["natureza"] == natureza))

    def bloco(tipo: Tipo, natureza: Natureza | None = None) -> dict:
        return {"planejado": total(tipo, "planejado_centavos", natureza), "realizado": total(tipo, "realizado_centavos", natureza)}

    return {
        "receitas": bloco(Tipo.RECEITA),
        "despesas": bloco(Tipo.DESPESA),
        "despesas_fixas": bloco(Tipo.DESPESA, Natureza.FIXA),
        "despesas_variaveis": bloco(Tipo.DESPESA, Natureza.VARIAVEL),
        "categorias": itens,
    }


def _resumo(args: dict, ctx: Contexto) -> dict:
    uid, mes = ctx.usuario.userId, args["mes"]
    resumo = calcular_resumo(ctx.repo.lancamentos_do_mes(uid, mes), ctx.repo.orcamentos_do_mes(uid, mes))
    if args.get("categoria"):
        alvo = args["categoria"].strip().lower()
        resumo["categorias"] = [c for c in resumo["categorias"] if c["categoria"].lower() == alvo]
    # valores formatados para o modelo não errar a conversão de centavos
    for c in resumo["categorias"]:
        for k in ("planejado", "realizado", "saldo"):
            c[k] = formatar_brl(c.pop(f"{k}_centavos"))
    for bloco in ("receitas", "despesas", "despesas_fixas", "despesas_variaveis"):
        resumo[bloco] = {k: formatar_brl(v) for k, v in resumo[bloco].items()}
    return {"mes": mes, **resumo}
