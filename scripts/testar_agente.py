"""Conversa com o agente pelo terminal, sem Telegram nem Function.

Usa o mesmo caminho do webhook (core/agent.py -> Foundry -> tools -> Cosmos), com o seu `az login`.
Lançamentos criados ficam pendentes; use /ok para confirmar. Ao sair, o que ficou pendente é cancelado.

Uso (na raiz do projeto):
    az login
    export FOUNDRY_PROJECT_ENDPOINT=https://<recurso>.services.ai.azure.com/api/projects/<projeto>
    export COSMOS_ENDPOINT=https://<conta>.documents.azure.com:443/
    uv run python scripts/testar_agente.py --telegram-id <seu-telegram-id>
    uv run python scripts/testar_agente.py --telegram-id <seu-telegram-id> --mensagem "gastei 87,50 no mercado hoje"

Comandos no modo interativo: /ok confirma os pendentes da sessão, /sair encerra.
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "function_app"))

from core.agent import Agente  # noqa: E402
from core.config import Settings  # noqa: E402
from core.models import Status, Tipo, formatar_brl  # noqa: E402
from core.repository import Repositorio  # noqa: E402
from core.tools import Contexto  # noqa: E402


def _mostrar_pendentes(ctx: Contexto, desde: int) -> None:
    for lanc in ctx.pendentes[desde:]:
        sinal = "-" if lanc.tipo == Tipo.DESPESA else "+"
        print(f"  [pendente] {sinal}{formatar_brl(lanc.valor_centavos)} · {lanc.categoria} · {lanc.natureza.value} · "
              f"{lanc.descricao} · {lanc.data:%d/%m/%Y}")


def _resolver_pendentes(ctx: Contexto, status: Status) -> None:
    for lanc in ctx.pendentes:
        ctx.repo.atualizar_status(ctx.usuario.userId, lanc.id, status)
    if ctx.pendentes:
        print(f"  ({len(ctx.pendentes)} lançamento(s) -> {status.value})")
    ctx.pendentes.clear()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--telegram-id", type=int, required=True)
    p.add_argument("--mensagem", help="envia uma única mensagem e sai")
    a = p.parse_args()

    settings = Settings(
        telegram_bot_token="",
        telegram_webhook_secret="",
        foundry_project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
        agent_name=os.environ.get("FOUNDRY_AGENT_NAME", "agente-orcamento"),
        cosmos_endpoint=os.environ["COSMOS_ENDPOINT"],
        cosmos_database=os.environ.get("COSMOS_DATABASE", "orcamento"),
        timezone=os.environ.get("TIMEZONE", "America/Sao_Paulo"),
    )
    repo = Repositorio(settings.cosmos_endpoint, settings.cosmos_database)
    usuario = repo.usuario_por_telegram(a.telegram_id)
    if usuario is None:
        sys.exit(f"Usuário com telegram_id {a.telegram_id} não cadastrado (scripts/cadastrar_usuario.py).")

    # A conversa do Foundry fica ligada à identidade que a criou: este script usa uma conversa própria,
    # só em memória, e nunca grava o conversation_id no Cosmos (senão derrubaria a conversa do bot em produção).
    usuario.conversation_id = None
    repo.salvar_usuario = lambda _usuario: None
    agente = Agente(settings, repo)
    ctx = Contexto(usuario=usuario, repo=repo)

    def enviar(texto: str) -> None:
        antes = len(ctx.pendentes)
        print(f"agente> {agente.processar(ctx, texto)}")
        _mostrar_pendentes(ctx, antes)

    try:
        if a.mensagem:
            enviar(a.mensagem)
            return
        print("Converse com o agente. /ok confirma pendentes, /sair encerra.")
        while True:
            try:
                texto = input("você> ").strip()
            except EOFError:
                break
            if texto == "/sair":
                break
            if texto == "/ok":
                _resolver_pendentes(ctx, Status.CONFIRMADO)
            elif texto:
                enviar(texto)
    finally:
        _resolver_pendentes(ctx, Status.CANCELADO)


if __name__ == "__main__":
    main()
