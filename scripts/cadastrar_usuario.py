"""Cadastra (ou atualiza) um usuário e suas categorias no Cosmos.

Uso:
    az login
    export COSMOS_ENDPOINT=...
    uv run python scripts/cadastrar_usuario.py --user-id claudio --nome Claudio --telegram-id 123456
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "function_app"))

from core.models import Usuario  # noqa: E402
from core.repository import Repositorio  # noqa: E402

CATEGORIAS_PADRAO = [
    "Salário", "Outras receitas",
    "Moradia", "Contas da casa", "Mercado", "Alimentação fora", "Transporte",
    "Saúde", "Educação", "Lazer", "Assinaturas", "Compras", "Presentes", "Outros",
]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--user-id", required=True)
    p.add_argument("--nome", required=True)
    p.add_argument("--telegram-id", type=int, required=True)
    a = p.parse_args()

    repo = Repositorio(os.environ["COSMOS_ENDPOINT"], os.environ.get("COSMOS_DATABASE", "orcamento"))
    existente = repo.usuario_por_telegram(a.telegram_id)
    usuario = Usuario(
        id=a.user_id,
        userId=a.user_id,
        nome=a.nome,
        telegram_id=a.telegram_id,
        categorias=existente.categorias if existente else CATEGORIAS_PADRAO,
        conversation_id=existente.conversation_id if existente else None,
    )
    repo.salvar_usuario(usuario)
    print(f"Usuário {usuario.userId} salvo com {len(usuario.categorias)} categorias.")


if __name__ == "__main__":
    main()
