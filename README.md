# Controle Orçamentário com agentes no Azure AI Foundry

Bot no Telegram que registra despesas e receitas em linguagem natural ou por foto de nota,
usando um agente do Azure AI Foundry, grava no Cosmos DB e alimenta um dashboard de
planejado x realizado. Multiusuário (finanças separadas), baixo custo.

## Estrutura

| Pasta | O que tem |
| --- | --- |
| `docs/arquitetura.md` | Desenho da solução e como cada recurso se conecta |
| `docs/decisoes.md` | Registro de decisões (ADRs) com os trade-offs |
| `docs/conceitos.md` | Glossário vivo: cada recurso/conceito explicado no contexto do projeto |
| `docs/roteiro-portal.md` | Passo a passo para criar os recursos pelo portal (fase 1, sem IaC) |
| `src/function_app/` | Azure Function: webhook do Telegram, execução das tools, API do dashboard |
| `scripts/` | Scripts auxiliares (criar/atualizar o agente no Foundry, seed de dados) |
| `dashboard/` | Front-end estático (Etapa 3) |
| `evals/` | Conjunto de avaliação da extração (Etapa 4) |

## Status

- [ ] Etapa 1: recursos criados pelo portal + modelo de dados
- [ ] Etapa 2: agente de captura no Telegram
- [ ] Etapa 3: dashboard planejado x realizado
- [ ] Etapa 4: mês de teste e avaliação
