# Registro de decisões (ADRs)

Formato curto: contexto, decisão, alternativas, consequências. Uma entrada por decisão relevante.

## ADR-001: Telegram como canal da fase 1
- **Contexto:** uso diário só pelo celular; dois usuários (eu e a Bia).
- **Decisão:** bot no Telegram.
- **Alternativas:** WhatsApp Cloud API (exige conta Business, número dedicado, cobrança por conversa);
  MCP no app do Claude (o raciocínio sairia do Foundry, enfraquecendo o objetivo do projeto).
- **Consequências:** custo zero de canal, suporte nativo a foto, áudio e botões. MCP e WhatsApp ficam para a fase 2.

## ADR-002: Uma implantação multiusuário, isolamento lógico por `userId`
- **Contexto:** finanças separadas; o free tier do Cosmos DB vale para uma conta por assinatura.
- **Decisão:** uma única infraestrutura; todo documento tem `userId`, que também é a partition key.
- **Alternativas:** uma implantação por pessoa (isolamento físico, mas o segundo Cosmos seria cobrado).
- **Consequências:** custo mínimo; exige teste automatizado garantindo que um usuário nunca lê dados do outro.

## ADR-003: Recursos criados pelo portal na fase 1; IaC na fase 2
- **Contexto:** prazo de um mês e objetivo de aprender vendo os recursos.
- **Decisão:** criar pelo portal seguindo `roteiro-portal.md`; Bicep na fase 2.
- **Alternativas:** Bicep desde o início (reprodutível, mas atrasa e esconde o que está sendo criado).
- **Consequências:** o roteiro precisa ser fiel ao que foi clicado. Na fase 2 dá para exportar o template
  do resource group como ponto de partida do Bicep.

## ADR-004: Azure Functions Flex Consumption + Python 3.13
- **Contexto:** carga baixíssima, pagar por uso; o projeto já está em Python 3.13 (uv).
- **Decisão:** Function App no plano Flex Consumption.
- **Alternativas:** Linux Consumption (legado, limitado a Python 3.12 e com aposentadoria anunciada);
  Container Apps (mais flexível, mais configuração).
- **Consequências:** escala a zero (cold start de alguns segundos); sem edição de código no portal.

## ADR-005: Confirmação humana fora do loop do agente
- **Contexto:** erro de extração é inevitável; um run do agente expira em ~10 minutos.
- **Decisão:** a tool `registrar_lancamento` grava o lançamento como `pendente`; o botão Confirmar do
  Telegram muda o status direto no Cosmos, sem chamar o modelo.
- **Alternativas:** gravar direto (rápido, mas erros entram no orçamento); manter o run aberto esperando
  (estoura timeout e prende a Function).
- **Consequências:** o dashboard só soma `confirmado`; pendentes antigos podem ser limpos periodicamente.

## ADR-006: Leitura de nota fiscal com o modelo multimodal do agente
- **Contexto:** reduzir número de serviços.
- **Decisão:** a foto vai como `input_image` para o mesmo modelo do agente.
- **Alternativas:** Azure Document Intelligence (modelo prebuilt de recibos; F0 com 500 páginas/mês grátis).
- **Consequências:** precisão será medida na Etapa 4; Document Intelligence é o plano B.

## ADR-007: Manter Foundry Prompt Agent (SDK azure-ai-projects + openai); LangGraph fica para a fase 2

- **Contexto:** a ideia de usar LangChain/LangGraph/Deep Agents surgiu antes de criar qualquer recurso no Azure. O código atual usa `azure-ai-projects` + cliente `openai` (Responses API) com um Prompt Agent versionado no Foundry e loop de function calling manual em `core/agent.py`. Fluxo pequeno: 4 tools, um passo, prazo de um mês.
- **Decisão:** manter o stack atual. LangGraph/LangChain ficam como estudo paralelo ou fase 2.
- **Alternativas:**
  - LangChain `create_agent` / LangGraph dentro da Function (exige checkpointer para memória e perde o versionamento do agente no Foundry).
  - LangGraph como hosted agent no Foundry (viável: identidade própria, escala a zero após 15 min ocioso, tracing no App Insights; mas preço, maturidade e passagem segura do `userId` ficaram sem confirmação, e o Responses não documenta metadados confiáveis).
  - Deep Agents: descartado, serve para planejamento longo e subagentes.
- **Consequências:** menos peças e traces/avaliações/versionamento nativos do Foundry para a Etapa 4. Perde-se flexibilidade de fluxo (nós separados, grafo explícito) e prende-se ao Foundry, mas `agent.py` e `scripts/criar_agente.py` são pequenos, então migrar depois é barato. Se migrar: grafo em módulo independente, `Contexto` (userId) injetado pelo código, e ADR-005 permanece.

## ADR-008: Visão do mês como imagem no Telegram, em vez de dashboard (por ora)

- **Contexto:** o dashboard exigiria hospedagem, autenticação e link seguro. O uso real é no celular, dentro do Telegram.
- **Decisão:** `/resumo` gera um cartão PNG (matplotlib, tema escuro estilo iOS, lista de medidores com a barra sob o nome); `/planejar` e `/manual` são tratados só pelo código, sem modelo. O manual é um carrossel de imagens embutido no pacote da Function e navegado por botões (`editMessageMedia`), sem Storage nem link público.
- **Alternativas:** dashboard web na própria Function com link mágico e token HMAC (desenhado, fica para a fase 2); imagens no Blob Storage.
- **Consequências:** zero infraestrutura extra e resposta rápida. Limites: o Telegram reduz fotos acima de 1280 px de lado (o cartão tem 720 px de largura e no máximo 7 categorias) e não há interação além dos botões.
