# Conceitos (glossário vivo)

Cada entrada: **o que é**, **papel aqui**, **conecta com**, **trade-off**. Atualizado a cada recurso criado.

## Resource group
- **O que é:** contêiner lógico de recursos no Azure; unidade de permissão, custo e exclusão.
- **Papel aqui:** `rg-orcamento` isola o projeto, então o custo dele aparece sozinho no Cost Management.
- **Trade-off:** apagar o RG apaga tudo de uma vez (bom para teste, perigoso em produção).

## Budget (Cost Management)
- **O que é:** limite mensal com alertas por e-mail.
- **Papel aqui:** alerta em 50/80/100% do teto do projeto.
- **Trade-off:** **não bloqueia gasto**, só avisa.

## Azure AI Foundry: resource, project, deployment, agent
- **Resource:** a conta (cobrança, rede, identidade).
- **Project:** agrupa agentes, conversas, avaliações e traces. Tem um endpoint próprio
  (copie do portal; termina em `/api/projects/<nome-do-projeto>`).
- **Deployment:** um modelo publicado (ex.: `gpt-4.1-mini`) que você chama pelo nome. Cobrança por token.
- **Prompt Agent:** modelo + instruções + tools, versionado (`create_version`). O runtime não tem custo
  extra; paga-se tokens e tools.
- **Conecta com:** a Function chama o agente via SDK `azure-ai-projects`, que expõe um cliente compatível
  com a OpenAI Responses API.
- **Trade-off:** function tools não podem ser editadas pelo portal; definimos via script (`scripts/criar_agente.py`).

## Function calling (tool use)
- **O que é:** o modelo devolve `function_call` com nome e argumentos JSON; **seu código executa** e devolve
  o resultado como `function_call_output`.
- **Papel aqui:** registrar lançamento, consultar resumo, definir orçamento, listar categorias.
- **Trade-off:** o modelo pode errar argumentos; por isso usamos `strict=True` (schema validado) e confirmação humana.

## Conversation (Responses API)
- **O que é:** histórico persistido no servidor; cada `responses.create(conversation=...)` continua dele.
- **Papel aqui:** uma conversa por usuário, id guardado no Cosmos.
- **Trade-off:** histórico longo = mais tokens por chamada. Fase 2: rotacionar a conversa periodicamente.

## Cosmos DB (NoSQL)
- **RU (Request Unit):** moeda de custo de cada operação. Ler 1 documento de 1 KB por id + partition key ≈ 1 RU.
- **Partition key:** campo que distribui os dados. Aqui `/userId`: toda consulta do dashboard é "dados do usuário X",
  então fica dentro de uma partição (barata). Query sem partition key varre todas (cross-partition, mais cara).
- **Free tier:** 1000 RU/s e 25 GB grátis; **só pode ser ativado na criação** e não vale para serverless.
- **Throughput compartilhado no database:** os containers dividem os 1000 RU/s, mantendo tudo dentro do free tier.
- **Trade-off:** `GROUP BY` e agregações são limitados comparados a SQL; agregamos em Python na Function.

## Azure Functions (Flex Consumption)
- **O que é:** código executado por eventos (aqui, HTTP), cobrado por execução e memória.
- **Papel aqui:** webhook do Telegram, execução das tools, API do dashboard.
- **Trade-off:** escala a zero = cold start de alguns segundos na primeira mensagem.

## Managed Identity e RBAC
- **O que é:** identidade gerenciada pelo Azure para um recurso; RBAC atribui papéis a ela.
- **Papel aqui:** a Function acessa Foundry, Cosmos e Key Vault sem chave no código.
- **Detalhe importante:** o Cosmos tem RBAC de **data plane** separado do RBAC do portal; o papel de dados
  é atribuído por CLI (ver roteiro).
- **Localmente:** `DefaultAzureCredential` usa seu `az login`, então seu usuário precisa dos mesmos papéis.

## Key Vault
- **O que é:** cofre de segredos.
- **Papel aqui:** guarda o token do bot e o secret do webhook. A Function lê via referência em app setting.

## Webhook do Telegram
- **O que é:** URL que o Telegram chama a cada update (mensagem ou clique em botão).
- **Segurança:** `setWebhook` com `secret_token`; o Telegram manda o valor no header
  `X-Telegram-Bot-Api-Secret-Token` e a Function rejeita qualquer chamada sem ele.
- **Idempotência:** o Telegram pode reenviar o mesmo update; guardamos `update_id` processados.

## Human in the loop
- Confirmação humana antes de uma ação ter efeito. Aqui: Confirmar/Cancelar antes do lançamento contar.

## Prompt injection
- Texto malicioso (inclusive numa nota fiscal) tentando mudar o comportamento do agente. Mitigação aqui:
  o `userId` vem do código, as tools só acessam a partição do usuário, e nada é gravado sem confirmação.
