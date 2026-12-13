# Controle Orçamentário com agentes no Azure AI Foundry

Bot no Telegram que registra despesas e receitas em linguagem natural ou por foto de nota, usando um agente do
Azure AI Foundry, grava no Cosmos DB e mostra o planejado × realizado em um cartão de imagem. Multiusuário
(finanças separadas por pessoa), baixo custo.

## O que o bot faz

| Você faz | O bot faz |
| --- | --- |
| Escreve `mercado 87,50` ou manda a foto da nota | O agente extrai valor, categoria, data e se é **fixa** ou **variável**; você confirma com um botão |
| `/resumo [mês]` | Cartão em imagem: saldo do mês, receitas e uma barra por categoria (planejado × realizado) |
| `/planejar [mês]` | Mostra o plano do mês e oferece copiar o anterior (tudo, só fixas ou do zero); lembrete no dia 1, às 8h |
| `/manual` (ou `/start`) | Manual de uso em carrossel de imagens |
| Pergunta `quanto gastei com mercado?` | O agente consulta o resumo e responde |

Manual completo: [`docs/manual-de-uso.md`](docs/manual-de-uso.md).

## Como funciona

```
Telegram ──webhook──▶ Azure Function ◀──tool calls──▶ Agente (Foundry, gpt-5-mini)
                          │  └─ comandos (/resumo, /planejar, /manual) tratados só pelo código, sem modelo
                          ├──▶ Cosmos DB (lançamentos, orçamentos, usuários)
                          └──▶ Key Vault (segredos)      Application Insights (logs)
```

- **Quem é o usuário** é decidido pelo código a partir do id do Telegram, nunca pelo modelo.
- **Confirmação humana** por botões inline, fora do loop do agente (lançamentos nascem `pendente`).
- Detalhes e trade-offs: [`docs/arquitetura.md`](docs/arquitetura.md) e [`docs/decisoes.md`](docs/decisoes.md).

## Estrutura

| Pasta | O que tem |
| --- | --- |
| `docs/` | Arquitetura, decisões (ADRs), glossário, roteiro do portal e o manual de uso |
| `src/function_app/` | Azure Function: webhook, agente, tools, comandos, gráfico, manual |
| `src/function_app/core/manual/` | Imagens do carrossel `/manual` (geradas por `scripts/gerar_manual.py`) |
| `src/function_app/core/fonts/` | Fonte Inter (licença OFL) usada nas imagens |
| `scripts/` | Criar/atualizar o agente, cadastrar usuário, testar o agente no terminal, gerar o manual, registrar o menu de comandos |
| `tests/` | Testes (pytest), sem depender de Azure nem Telegram |
| `dashboard/`, `evals/` | Fase 2 (dashboard) e Etapa 4 (avaliação) |

## Rodando localmente

```bash
uv sync
uv run pytest                                   # testes
uv run python scripts/testar_agente.py          # conversa com o agente no terminal (precisa de az login)
uv run python scripts/gerar_manual.py           # regenera as imagens do /manual após mudar o texto
```

## Publicar e operar

```bash
cd src/function_app && func azure functionapp publish <function-app> --python   # deploy
uv run python scripts/cadastrar_usuario.py --user-id <id> --nome <nome> --telegram-id <id-do-telegram>
FOUNDRY_PROJECT_ENDPOINT=<endpoint> FOUNDRY_MODEL_DEPLOYMENT=<deployment> uv run python scripts/criar_agente.py
```

Se mudar o schema das tools, publique a Function **antes** de criar a nova versão do agente. Os segredos ficam no
Key Vault; o repositório é público e não deve conter ids, endpoints nem tokens. O menu de comandos do bot é registrado
com `scripts/registrar_comandos.py` (instruções no cabeçalho do arquivo).

## Status

- [x] Etapa 1: recursos criados pelo portal + modelo de dados
- [x] Etapa 2: agente de captura no Telegram (texto e foto), `/resumo`, `/planejar`, `/manual`
- [ ] Etapa 3: dashboard planejado × realizado (adiado para a fase 2; o cartão do `/resumo` cobre o essencial)
- [ ] Etapa 4: mês de teste e avaliação (plano completo em [`docs/plano-evals.md`](docs/plano-evals.md))
  - [x] Foto de recibo e várias despesas numa frase testadas em produção; avisos de duplicidade, data e mês no cartão de confirmação
  - [ ] Evals em `evals/`: ~40 casos de texto + fotos, 3 repetições, critérios por grupo, relatório por versão do agente
  - [ ] Medir a latência (mediana e pior caso), com foto e sem
