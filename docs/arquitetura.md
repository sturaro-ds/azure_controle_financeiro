# Arquitetura

> O diagrama completo, com cada recurso e o que ele faz, está no [README](../README.md#arquitetura).

```mermaid
flowchart LR
    TG["Telegram (bot)<br/>texto, foto e botões"] -- webhook --> FN["Azure Functions<br/>(Flex Consumption, Python 3.13)"]
    FN <-- "Responses API<br/>tool calls" --> AG["Agente no Foundry<br/>(Prompt Agent + modelo mini)"]
    FN -- "grava / consulta" --> DB[("Cosmos DB NoSQL<br/>PK /userId")]
    FN -- "cartão, botões, lembrete" --> TG
    FN -. logs/traces .-> AI["Application Insights"]
    FN -. segredos .-> KV["Key Vault"]
    DASH["Dashboard web<br/>(fase 2, não construído)"] -. "API /resumo" .-> FN
```

## Fluxo de uma mensagem

1. O usuário manda "mercado 87,50 no débito" (ou uma foto) no Telegram.
2. O Telegram faz POST no webhook da Function, com um header secreto que provamos ser dele.
3. A Function descobre o `userId` a partir do `telegramId` (lista de usuários permitidos).
   **Quem decide o usuário é o código, nunca o modelo.**
4. A Function envia a mensagem ao agente pela Responses API, na conversa (`conversation`) daquele usuário.
5. O agente responde com um `function_call` (ex.: `registrar_lancamento`). O modelo não executa nada:
   ele só pede. A Function executa a tool.
6. `registrar_lancamento` grava o lançamento como **pendente** e a Function manda ao Telegram
   um resumo com botões Confirmar / Cancelar.
7. O clique no botão chega como `callback_query` no mesmo webhook. A Function muda o status para
   `confirmado` direto no Cosmos, sem passar pelo agente (mais barato e determinístico).

## Por que a confirmação não fica "esperando" dentro do agente

Um run do agente expira em ~10 minutos e a Function não deve ficar parada esperando o humano.
Por isso o padrão é: o agente cria o rascunho, a confirmação é um evento separado.
Ver ADR-005 em `decisoes.md`.

## Como os recursos se conectam (identidade)

| De | Para | Como autentica |
| --- | --- | --- |
| Telegram | Function | Header `X-Telegram-Bot-Api-Secret-Token` |
| Function | Telegram | Token do bot (guardado no Key Vault) |
| Function | Foundry | Managed Identity da Function + papel RBAC no projeto do Foundry |
| Function | Cosmos | Managed Identity + papel de dados do Cosmos (RBAC de data plane) |
| Dashboard | Function (API) | Login do Static Web Apps, usuário mapeado para `userId` |
