# Roteiro de criação pelo portal (fase 1, sem IaC)

Anote em cada passo os nomes reais que você usou; eles viram as variáveis de `local.settings.json`
e, na fase 2, o Bicep. Itens marcados com **(confirmar)** são pontos em que a interface ou os nomes
do portal mudam com frequência.

Convenção de nomes sugerida: `<tipo>-orcamento-<sufixo>` (ex.: `cosmos-orcamento-cs01`).
Região: use a mesma para tudo, numa região que tenha o modelo escolhido (ex.: East US 2) **(confirmar no catálogo)**.

## 1. Resource group e budget
1. Resource groups > Create > `rg-orcamento`. Tags: `projeto=orcamento`, `ambiente=dev`.
2. Cost Management > Budgets > Add, escopo = `rg-orcamento`. Valor mensal baixo (ex.: R$ 50 / US$ 10).
   Alertas em 50%, 80% e 100% (Actual) para o seu e-mail.
> Lembrete: budget só alerta, não para os recursos.

## 2. Cosmos DB (fazer com cuidado: o free tier só pode ser ligado na criação)
1. Create > Azure Cosmos DB > **Azure Cosmos DB for NoSQL**.
2. Capacity mode: **Provisioned throughput** (serverless não tem free tier).
3. **Apply Free Tier Discount: Apply.** Se a opção não aparecer, outra conta da assinatura já usa o free tier.
4. Marque "Limit total account throughput" (impede passar dos 1000 RU/s gratuitos).
5. Depois de criado: Data Explorer > New Database `orcamento` com **throughput compartilhado** manual de 1000 RU/s.
6. Containers (todos dentro do database, partition key `/userId`):
   - `transactions`
   - `budgets`
   - `users`
   - `processed_updates` (idempotência do Telegram; opcional: TTL de 7 dias)

## 3. Foundry
1. No portal do Foundry (ai.azure.com), crie um **projeto novo** (isso cria também o recurso Foundry) em `rg-orcamento`.
2. Models > Deploy: um modelo mini multimodal com function calling (o exemplo da Microsoft usa `gpt-4.1-mini`)
   **(confirmar disponibilidade e se há versão mais nova)**. Tipo de deployment: Global Standard (pago por token).
3. Copie o **project endpoint** (termina em `/api/projects/<nome>`) e o nome do deployment.
4. O agente em si é criado por script (`scripts/criar_agente.py`), porque function tools não são editáveis no portal.

## 4. Key Vault
1. Create > Key Vault em `rg-orcamento`, modelo de permissão **Azure RBAC**.
2. Dê a você mesmo o papel **Key Vault Secrets Officer** para criar segredos.
3. Segredos: `telegram-bot-token` (do BotFather, passo 6) e `telegram-webhook-secret` (string aleatória longa).

## 5. Function App
1. Create > Function App > **Flex Consumption**, runtime **Python 3.13**, em `rg-orcamento`.
   Deixe criar o Storage Account e o Application Insights.
2. Identity > System assigned: **On**. Anote o Object (principal) ID.
3. Papéis para a identidade da Function (e para o seu usuário, para rodar local):
   - No projeto/recurso Foundry: **Foundry User** (antigo Azure AI User).
   - No Key Vault: **Key Vault Secrets User**.
   - No Cosmos (data plane, só por CLI):
     ```bash
     az cosmosdb sql role assignment create \
       --account-name <cosmos> --resource-group rg-orcamento \
       --scope "/" --principal-id <principal-id> \
       --role-definition-id 00000000-0000-0000-0000-000000000002   # Built-in Data Contributor
     ```
4. Environment variables (app settings), iguais a `src/function_app/local.settings.example.json`.
   Para os segredos use referência: `@Microsoft.KeyVault(VaultName=<kv>;SecretName=telegram-bot-token)`.

## 6. Bot do Telegram
1. No Telegram, fale com `@BotFather` > `/newbot`. Guarde o token no Key Vault.
2. Descubra seu `telegramId` (ex.: mandando uma mensagem e lendo o update em `getUpdates` antes do webhook existir).
3. Após o deploy da Function, registre o webhook (o domínio está em Function App > Overview > Default domain):
   ```bash
   curl -s "https://api.telegram.org/bot<TOKEN>/setWebhook" \
     --data-urlencode "url=https://<default-domain-da-function>/api/telegram/webhook" \
     --data-urlencode "secret_token=<telegram-webhook-secret>" \
     --data-urlencode 'allowed_updates=["message","callback_query"]'
   ```
