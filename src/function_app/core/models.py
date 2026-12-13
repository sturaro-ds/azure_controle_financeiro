"""Modelo de dados (documentos do Cosmos DB).

Regras:
- Todo documento tem `userId`, que é a partition key de todos os containers (ADR-002).
- Dinheiro em centavos (int) para evitar erro de ponto flutuante.
- `mes` (AAAA-MM) é redundante com `data`, mas deixa as consultas do dashboard simples e baratas.
"""
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field


def para_centavos(valor: float | str | Decimal) -> int:
    return int((Decimal(str(valor)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def formatar_brl(centavos: int) -> str:
    sinal = "-" if centavos < 0 else ""
    reais, cent = divmod(abs(centavos), 100)
    return f"{sinal}R$ {reais:,}".replace(",", ".") + f",{cent:02d}"


class Tipo(StrEnum):
    DESPESA = "despesa"
    RECEITA = "receita"


class Status(StrEnum):
    PENDENTE = "pendente"
    CONFIRMADO = "confirmado"
    CANCELADO = "cancelado"


class Natureza(StrEnum):
    FIXA = "fixa"
    VARIAVEL = "variavel"


class Lancamento(BaseModel):
    """Container `transactions`."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    userId: str
    tipo: Tipo
    valor_centavos: int = Field(gt=0)
    data: date
    mes: str  # AAAA-MM
    categoria: str
    natureza: Natureza = Natureza.VARIAVEL  # fixa = recorrente de valor previsível (aluguel, parcela, mensalidade)
    descricao: str
    origem: str = "texto"  # texto | foto
    status: Status = Status.PENDENTE
    criado_em: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Orcamento(BaseModel):
    """Container `budgets`: valor planejado por mês, categoria e natureza. id = '<mes>:<categoria>:<natureza>'.

    Uma categoria pode ter as duas linhas (ex.: Transporte fixa = parcela do carro; Transporte variável = Uber).
    """

    id: str
    userId: str
    mes: str
    categoria: str
    tipo: Tipo = Tipo.DESPESA  # receita planejada (ex.: salário) também entra aqui
    natureza: Natureza
    planejado_centavos: int = Field(ge=0)


class Usuario(BaseModel):
    """Container `users`. id = userId."""

    id: str
    userId: str
    nome: str
    telegram_id: int
    categorias: list[str]
    conversation_id: str | None = None
