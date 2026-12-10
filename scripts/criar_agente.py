"""Cria (ou cria nova versão de) o agente no Foundry com instruções e function tools.

Por que script e não portal: o portal não permite editar function tools.
Cada execução gera uma nova versão do agente; a Function usa a mais recente pelo nome.

Uso:
    az login
    export FOUNDRY_PROJECT_ENDPOINT=...  FOUNDRY_MODEL_DEPLOYMENT=gpt-4.1-mini
    uv run python scripts/criar_agente.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "function_app"))

from azure.ai.projects import AIProjectClient  # noqa: E402
from azure.ai.projects.models import FunctionTool, PromptAgentDefinition  # noqa: E402
from azure.identity import DefaultAzureCredential  # noqa: E402

from core.prompts import INSTRUCOES  # noqa: E402
from core.tools import SCHEMAS  # noqa: E402

AGENT_NAME = os.environ.get("FOUNDRY_AGENT_NAME", "agente-orcamento")


def main() -> None:
    tools = [
        FunctionTool(name=s["name"], description=s["description"], parameters=s["parameters"], strict=True)
        for s in SCHEMAS
    ]
    with AIProjectClient(
        endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential()
    ) as project:
        agente = project.agents.create_version(
            agent_name=AGENT_NAME,
            definition=PromptAgentDefinition(
                model=os.environ["FOUNDRY_MODEL_DEPLOYMENT"],
                instructions=INSTRUCOES,
                tools=tools,
            ),
        )
        print(f"Agente {agente.name} versão {agente.version} criado.")


if __name__ == "__main__":
    main()
