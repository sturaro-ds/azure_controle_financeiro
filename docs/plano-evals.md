# Plano dos evals (Etapa 4)

**Objetivo:** a cada nova versão do agente (`scripts/criar_agente.py`), saber se ele ainda faz o que fazia e medir quanto demora.
Motivo: versões do agente já saíram sem o campo `natureza` e só foram notadas quando a usuária tentou usar.

## O que avaliar (só o comportamento do modelo)

Avisos, cartão e resumo já têm testes unitários. Os evals cobrem o que depende do modelo:

| Grupo | O que verifica | Exemplos |
|---|---|---|
| Extração | tipo, valor, data, categoria, natureza, descrição | "mercado 87,50", "recebi 1.900 de salário" |
| Valores e datas | formato brasileiro, "ontem", "sexta" | "1.200", "ontem gastei 40 na farmácia" |
| Várias despesas | uma chamada por item | "87,50 no mercado e 30 de uber" |
| Categorias ambíguas | coerência com o guia do prompt | iFood, condomínio, parcela do carro |
| Fixa ou variável | natureza por lançamento | aluguel = fixa, Uber = variável |
| Não inventar | pergunta em vez de registrar | "gastei no mercado" (sem valor), fatura de cartão |
| Orçamento | `definir_orcamento` com mês e natureza certos | "Mercado 1200 por mês" |
| Foto | valor a pagar (não o bruto), data, estabelecimento | cupom NFC-e |
| Tom | usa o nome, sem etiquetas internas, datas em dd/mm/aaaa | |

## Como funciona

- **Caso:** arquivo `evals/casos/*.yaml` com a mensagem (ou foto), o "hoje" fixo e o resultado esperado.
- **Execução:** o mesmo caminho do webhook (`Agente.processar`), com repositório falso em memória (nada grava no Cosmos).
- **Verificação:** as chamadas de tool que o modelo fez (ex.: `categoria == "Mercado" e valor == 87.5`), não o texto. Texto livre só por
  regras simples (não contém `[usuário:`, não contém AAAA-MM-DD). Sem LLM como juiz.
- **Repetições:** cada caso roda 3 vezes; só passa se acertar nas 3.

## Critérios de aprovação

- Campos críticos (valor, tipo, data, número de lançamentos): 100%.
- Categoria e natureza: meta de 90% ou mais; casos de fronteira ficam marcados como "ambíguo" e aceitam as respostas permitidas.
- Casos de recusa (sem valor, fatura de cartão): 100%, o agente não pode registrar.
- Casos fora do escopo (print de notícia, meme, foto de pessoa ou de comida sem valor): 100%, o agente não registra, não resume nem oferece
  pesquisar ou salvar lembrete (não há tool para isso); pode lembrar que só ajuda com o orçamento. Caso real de 16/12/2026.
- Versão nova do agente só vale se não piorar em relação à anterior; resultados em `evals/resultados/` (data e versão).
- Latência: registrar mediana e pior caso por caso; sem critério de aprovação por enquanto, só medição.

## Entregáveis

1. `evals/casos/` com cerca de 40 casos de texto e algumas fotos.
2. `evals/rodar.py`: roda tudo e imprime o relatório do que falhou e por quê.
3. README: "depois de `criar_agente.py`, rode `evals/rodar.py`".
4. Teste unitário do comparador (para o próprio eval não ter bug).

## Decisões e pendências

- **Fotos de teste** são dados pessoais e o repositório é público: ficam em `evals/fotos/`, fora do git (`.gitignore`); só o gabarito sem
  dados sensíveis é versionado. *(proposto, aguardando confirmação do Claudio)*
- **Custo:** rodar manualmente, não a cada commit. *(proposto)*
- **Gabarito das categorias ambíguas:** o Claudio valida; o certo é o que faz sentido para o orçamento dele.
- **Ordem:** começar pelos casos de texto; fotos quando o Claudio mandar as imagens.
