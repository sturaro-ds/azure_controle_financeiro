"""Acesso ao Cosmos DB.

Autenticação: DefaultAzureCredential. No Azure usa a Managed Identity da Function;
localmente usa o seu `az login`. Nenhuma chave do Cosmos no código.

Toda operação recebe `user_id` e passa `partition_key=user_id`: isso garante o isolamento
entre usuários (ADR-002) e mantém as queries dentro de uma partição (mais baratas em RU).
"""
from datetime import datetime, timezone

from azure.cosmos import CosmosClient
from azure.cosmos.exceptions import CosmosResourceExistsError, CosmosResourceNotFoundError
from azure.identity import DefaultAzureCredential

from .models import Lancamento, Orcamento, Status, Usuario

PARTICAO_SISTEMA = "_sistema"


class Repositorio:
    def __init__(self, endpoint: str, database: str, credential=None):
        client = CosmosClient(endpoint, credential=credential or DefaultAzureCredential())
        db = client.get_database_client(database)
        self._lancamentos = db.get_container_client("transactions")
        self._orcamentos = db.get_container_client("budgets")
        self._usuarios = db.get_container_client("users")
        self._updates = db.get_container_client("processed_updates")

    # ---------- usuários ----------
    def usuario_por_telegram(self, telegram_id: int) -> Usuario | None:
        # Única query entre partições do projeto: o container de usuários é minúsculo,
        # então o custo é irrelevante. Alternativa: cache em memória.
        itens = list(
            self._usuarios.query_items(
                "SELECT * FROM c WHERE c.telegram_id = @tid",
                parameters=[{"name": "@tid", "value": telegram_id}],
                enable_cross_partition_query=True,
            )
        )
        return Usuario.model_validate(itens[0]) if itens else None

    def listar_usuarios(self) -> list[Usuario]:
        # Container minúsculo (poucas pessoas): a query entre partições custa quase nada. Usado só no lembrete mensal.
        itens = self._usuarios.query_items("SELECT * FROM c", enable_cross_partition_query=True)
        return [Usuario.model_validate(i) for i in itens]

    def salvar_usuario(self, usuario: Usuario) -> None:
        self._usuarios.upsert_item(usuario.model_dump(mode="json"))

    # ---------- lançamentos ----------
    def criar_lancamento(self, lancamento: Lancamento) -> None:
        self._lancamentos.create_item(lancamento.model_dump(mode="json"))

    def obter_lancamento(self, user_id: str, lancamento_id: str) -> Lancamento | None:
        try:
            item = self._lancamentos.read_item(item=lancamento_id, partition_key=user_id)
        except CosmosResourceNotFoundError:
            return None
        return Lancamento.model_validate(item)

    def lancamentos_ativos_com_prefixo(self, user_id: str, prefixo: str) -> list[Lancamento]:
        """Acha lançamentos confirmados ou pendentes pelo começo do id (o modelo costuma citar só os 8 primeiros caracteres)."""
        itens = self._lancamentos.query_items(
            "SELECT * FROM c WHERE STARTSWITH(c.id, @p) AND c.status IN ('confirmado', 'pendente')",
            parameters=[{"name": "@p", "value": prefixo}],
            partition_key=user_id,
        )
        return [Lancamento.model_validate(i) for i in itens]

    def atualizar_status(self, user_id: str, lancamento_id: str, status: Status) -> Lancamento | None:
        lancamento = self.obter_lancamento(user_id, lancamento_id)
        if lancamento is None:
            return None
        lancamento.status = status
        self._lancamentos.replace_item(item=lancamento.id, body=lancamento.model_dump(mode="json"))
        return lancamento

    def lancamentos_do_mes(self, user_id: str, mes: str, status: Status = Status.CONFIRMADO) -> list[Lancamento]:
        itens = self._lancamentos.query_items(
            "SELECT * FROM c WHERE c.mes = @mes AND c.status = @status",
            parameters=[{"name": "@mes", "value": mes}, {"name": "@status", "value": status.value}],
            partition_key=user_id,
        )
        return [Lancamento.model_validate(i) for i in itens]

    # ---------- orçamentos ----------
    def salvar_orcamento(self, orcamento: Orcamento) -> None:
        self._orcamentos.upsert_item(orcamento.model_dump(mode="json"))

    def orcamentos_do_mes(self, user_id: str, mes: str) -> list[Orcamento]:
        itens = self._orcamentos.query_items(
            "SELECT * FROM c WHERE c.mes = @mes",
            parameters=[{"name": "@mes", "value": mes}],
            partition_key=user_id,
        )
        return [Orcamento.model_validate(i) for i in itens]

    # ---------- idempotência do webhook ----------
    def marcar_update_processado(self, update_id: int) -> bool:
        """True se é a primeira vez que vemos esse update; False se é reenvio do Telegram.

        Usa a unicidade do `id` no Cosmos como trava: o segundo create falha com 409.
        """
        try:
            self._updates.create_item(
                {
                    "id": str(update_id),
                    "userId": PARTICAO_SISTEMA,
                    "recebido_em": datetime.now(timezone.utc).isoformat(),
                }
            )
            return True
        except CosmosResourceExistsError:
            return False
