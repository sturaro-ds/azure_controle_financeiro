# Controle Orçamentário com agentes no Azure AI Foundry

Bot no Telegram que registra despesas e receitas em linguagem natural ou por foto de nota, usando um agente do
Azure AI Foundry, grava no Cosmos DB e mostra o planejado × realizado em um cartão de imagem. Multiusuário
(finanças separadas por pessoa), baixo custo.

## O que o bot faz

| Você faz | O bot faz |
| --- | --- |
| Escreve `mercado 87,50` ou manda a foto da nota | O agente extrai valor, categoria, data e se é **fixa** ou **variável**; você confirma com um botão |
| `/resumo [mês]` | Cartão em imagem: saldo atual e projeção até o fim do mês, receitas e despesas em blocos de fixas e variáveis, com uma barra por categoria (planejado × realizado) |
| `/planejar [mês]` | Mostra o plano do mês e oferece copiar o anterior (tudo, só fixas ou do zero); lembrete no dia 1, às 8h |
| `/manual` (ou `/start`) | Manual de uso: menu de temas em imagens (`/start` mostra uma boas-vindas curta) |
| Pergunta `quanto gastei com mercado?` | O agente consulta o resumo e responde |

Manual completo: [`docs/manual-de-uso.md`](docs/manual-de-uso.md).

## Arquitetura

```mermaid
flowchart TB
    classDef ext fill:#e8f1ff,stroke:#0a84ff,color:#0b2a55
    classDef fn fill:#fff4e0,stroke:#ff9f0a,color:#4a2f00
    classDef ia fill:#f1e8ff,stroke:#8e5cf6,color:#2d1259
    classDef dado fill:#e6f7ec,stroke:#30a35a,color:#0d3a1e
    classDef infra fill:#f2f2f7,stroke:#8e8e93,color:#1c1c1e

    subgraph USO["👤 Usuários (Sturaro, Bia...)"]
        TG["📱 Telegram<br/>bot com menu, botões e fotos"]
    end

    subgraph AZ["☁️ Azure"]
        subgraph FN["⚡ Azure Functions · Flex Consumption · Python"]
            direction TB
            WH["🔔 telegram_webhook<br/>valida o segredo, identifica o usuário<br/>pelo id do Telegram, evita reprocessar"]
            CMD["🧭 Comandos sem modelo<br/>/resumo · /planejar · /manual<br/>cartão PNG, cópia do plano, menu do manual"]
            LOOP["🔁 Loop do agente<br/>chama o modelo, executa as tools,<br/>devolve o resultado"]
            TOOLS["🛠️ Tools<br/>registrar_lancamento · definir_orcamento<br/>consultar_resumo · listar_categorias"]
            AVI["⚠️ Avisos e botões<br/>duplicidade, data futura ou antiga,<br/>outro mês · Confirmar / Cancelar"]
            TIM["⏰ lembrete_mensal<br/>dia 1, 8h: convida a planejar"]
        end

        subgraph IA["🧠 Azure AI Foundry"]
            AG["Prompt Agent versionado<br/>instruções + schemas das tools"]
            MD["Modelo gpt-5-mini<br/>lê texto e foto de nota"]
        end

        subgraph DB["🗄️ Cosmos DB (NoSQL · partição /userId)"]
            direction TB
            C1[("transactions<br/>lançamentos")]
            C2[("budgets<br/>planejado por mês")]
            C3[("users<br/>nome, categorias, conversa")]
            C4[("processed_updates<br/>trava de idempotência")]
        end

        KV["🔐 Key Vault<br/>token do bot e segredo do webhook"]
        AI["📈 Application Insights<br/>logs, traces e latência"]
    end

    TG -- "webhook: texto, foto, cliques" --> WH
    WH --> CMD
    WH --> LOOP
    LOOP -- "function_call" --> TOOLS
    TOOLS --> AVI
    LOOP <== "Responses API" ==> AG
    AG --- MD
    FN <== "lê e grava" ==> DB
    FN -. "segredos" .-> KV
    FN -. "telemetria" .-> AI
    FN == "respostas, cartões, botões, lembrete" ==> TG

    class TG ext
    class WH,CMD,LOOP,TOOLS,AVI,TIM fn
    class AG,MD ia
    class C1,C2,C3,C4 dado
    class KV,AI infra
```

### O que cada peça faz

| Recurso | Para que serve | O que faz neste projeto |
| --- | --- | --- |
| **Telegram** | Interface do usuário | Recebe texto, foto e cliques nos botões; mostra o cartão do `/resumo`, o menu e os temas do `/manual` e os cartões de confirmação |
| **Azure Functions** (`telegram_webhook`) | Cérebro de orquestração, sem servidor e com cobrança por uso | Valida o segredo do Telegram, descobre quem é o usuário **pelo código** (nunca pelo modelo), descarta reenvios e decide: comando, clique em botão ou conversa com o agente |
| **Azure Functions** (`lembrete_mensal`) | Rotina agendada | No dia 1, às 8h (Brasília), convida cada usuário a planejar o mês |
| **Azure AI Foundry** (Prompt Agent + `gpt-5-mini`) | Entende linguagem natural e lê fotos de nota | Transforma "mercado 87,50" ou a foto do cupom em chamadas de tool (valor, categoria, data, fixa ou variável). Só **pede** as ações; quem executa é a Function |
| **Cosmos DB** | Banco de dados serverless, isolado por `userId` | `transactions` (lançamentos), `budgets` (planejado por mês, categoria e natureza), `users` (nome, categorias, conversa), `processed_updates` (impede lançar duas vezes o mesmo envio do Telegram) |
| **Key Vault** | Cofre de segredos | Guarda o token do bot e o segredo do webhook; a Function lê por referência, sem segredo no código |
| **Application Insights** | Observabilidade | Logs, falhas e latência das requisições |
| **Identidade gerenciada + RBAC** | Autenticação sem senha entre os recursos | A Function acessa Foundry, Cosmos e Key Vault sem chaves no código |

### Caminho de uma mensagem

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuário
    participant T as Telegram
    participant F as Function (webhook)
    participant A as Agente (Foundry)
    participant D as Cosmos DB

    U->>T: "mercado 87,50" ou foto da nota
    T->>F: webhook
    F->>D: reenvio? (processed_updates) · quem é o usuário? (users)
    F->>A: mensagem + [hoje] + [usuário] na conversa dele
    A-->>F: function_call registrar_lancamento
    F->>D: grava o lançamento como pendente
    F->>D: procura duplicidade no mês
    F-->>A: resultado da tool
    A-->>F: resposta curta ao usuário
    F->>T: resposta + cartão com avisos e botões
    U->>T: toca em Confirmar
    T->>F: callback_query
    F->>D: status = confirmado (sem passar pelo agente)
    F->>T: cartão marcado com ✅
```

### Decisões de projeto que moldam o desenho

- **Quem é o usuário** é decidido pelo código a partir do id do Telegram, nunca pelo modelo.
- **Confirmação humana** por botões, fora do loop do agente: o lançamento nasce `pendente` e só vira `confirmado` com o clique.
  Mais barato, determinístico e sem run do agente esperando um humano.
- **Avisos do cartão** (duplicidade, data futura ou antiga, outro mês) são calculados no código, então sempre aparecem.
- **Comandos** (`/resumo`, `/planejar`, `/manual`) não usam modelo: resposta rápida, custo zero e resultado previsível.
- **Fase 2** (planejada): dashboard web e LangGraph, se o tempo de resposta ou a complexidade pedirem.
- Detalhes e trade-offs: [`docs/arquitetura.md`](docs/arquitetura.md) e [`docs/decisoes.md`](docs/decisoes.md).

## Estrutura

| Pasta | O que tem |
| --- | --- |
| `docs/` | Arquitetura, decisões (ADRs), glossário, roteiro do portal e o manual de uso |
| `src/function_app/` | Azure Function: webhook, agente, tools, comandos, gráfico, manual |
| `src/function_app/core/manual/` | Imagens do `/manual` (menu e temas) (geradas por `scripts/gerar_manual.py`) |
| `src/function_app/core/fonts/` | Fonte Inter (licença OFL) usada nas imagens |
| `src/function_app/core/assets/` | Mascote Stu (gerado por `scripts/gerar_mascote.py`) |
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
