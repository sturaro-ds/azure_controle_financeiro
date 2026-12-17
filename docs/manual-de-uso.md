# Manual de uso do bot de orçamento

Este manual explica como usar o bot no Telegram. No próprio bot, o comando `/manual` abre um menu de temas (Começar em 1 minuto, Lançar, Planejar, Resumo e Categorias) em imagens curtas.

## 1. Primeiro acesso

1. Abra o bot no Telegram e toque em **Iniciar** (ou envie `/start`).
2. Se o bot responder *"Usuário não cadastrado. Seu id do Telegram é N"*, envie esse número para quem administra o bot. O cadastro é feito uma vez, e cada pessoa tem as suas finanças separadas.
3. Depois de cadastrada, é só conversar.

## 2. Comandos (menu)

| Comando | O que faz |
| --- | --- |
| `/manual` | Abre o menu do manual (use ‹ e › dentro de um tema e ☰ Temas para voltar). `/ajuda` faz o mesmo; `/start` mostra uma boas-vindas curta com o botão do guia de 1 minuto. |
| `/resumo` | Cartão do mês atual: saldo, receitas, despesas e uma barra por categoria (planejado × realizado). |
| `/resumo 2026-11` ou `/resumo 11/2026` | O mesmo cartão para outro mês. |
| `/planejar` | Planejamento do mês: mostra o plano e, se o mês estiver vazio, oferece copiar o do mês anterior. |
| `/planejar 2027-01` | O mesmo para outro mês. |
| `/categorias` | Mostra a sua lista de categorias e como criar ou excluir. |

Tudo o que não é comando é conversa livre com o agente (seções 3, 4 e 7).

## 3. Planejar o mês (`/planejar`)

O planejamento é feito **todo mês**, de propósito: parcelas terminam e valores mudam, então nada é herdado sem você ver.

1. Envie `/planejar` (no dia 1 o bot também manda um lembrete às 8h).
2. Se o mês ainda não tem plano, o bot mostra o plano do mês anterior, agrupado em receitas, despesas fixas e despesas variáveis, com o saldo planejado.
3. Escolha um botão:
   - **Copiar tudo:** traz todas as linhas.
   - **Copiar só as fixas:** traz receitas e despesas fixas; você define as variáveis.
   - **Começar do zero:** em branco.
4. Ajuste pelo chat, em linguagem natural:
   - `mercado variável 1300`
   - `condomínio 980 fixa`
   - `salário 6000 fixa`
   - `transporte fixa 1150 e transporte variável 400`

A cópia nunca sobrescreve o que você já ajustou, e tocar duas vezes não duplica nada.

## 4. Lançar despesas e receitas

Escreva do jeito que falaria. O agente descobre valor, categoria, data e se é fixa ou variável.

| Você escreve | O bot entende |
| --- | --- |
| `mercado 87,50` | Despesa de R$ 87,50, Mercado, variável, hoje |
| `uber 23,50 ontem` | Despesa, Transporte, variável, data de ontem |
| `parcela do carro 1150` | Despesa, Transporte, **fixa** |
| `condomínio 980` | Despesa, Moradia, **fixa** (a água já vem no rateio) |
| `conta de luz 142,30` | Despesa, Contas da casa, variável |
| `mensalidade da faculdade 1200` | Despesa, Educação, fixa |
| `curso de inglês avulso 300` | Despesa, Educação, variável |
| `recebi o salário 6000` | Receita, Salário, fixa |
| `freela 800` | Receita, Outras receitas, variável |

**Foto de nota ou recibo:** envie a foto (com ou sem legenda). O bot lê o valor, o local e a data.

**Mensagem de voz:** grave um áudio de até 1 minuto (`gastei quinze no mercado`). O bot responde `🎙️ Entendi: "…"` e segue como se você tivesse escrito, então confira o valor no cartão de confirmação.

**Confirmação:** todo lançamento chega com os botões **Confirmar** e **Cancelar**. Só os confirmados entram nos resumos.

**Quando falta informação**, o bot pergunta em vez de adivinhar: sem valor (`gastei no mercado`), fatura de cartão (para não contar duas vezes as compras já lançadas) ou transferência.

### Ver e cancelar lançamentos

Peça pelo chat, em linguagem natural:

- `o que lancei hoje?` ou `lista os lançamentos de mercado de dezembro`: o bot lista o que está confirmado.
- `cancela o mercado de 87,50` ou `lancei o uber errado, apaga`: o bot acha o lançamento e mostra um cartão com os botões **Cancelar lançamento** e **Manter**. Se mais de um combinar, ele pergunta qual.

Nada é cancelado sem o seu toque no botão. O lançamento cancelado deixa de entrar nos resumos (fica guardado com o status "cancelado"). Para corrigir um valor, cancele o antigo e lance o certo; editar direto ainda não existe.

### Fixa × variável

- **Fixa:** valor previsível que se repete (aluguel, condomínio, parcela, mensalidade, salário).
- **Variável:** muda a cada mês ou é eventual (mercado, luz, Uber, lazer, freela).

Cada lançamento tem a sua natureza; a mesma categoria pode ter as duas (Transporte fixa = parcela do carro, Transporte variável = Uber).

### Categorias e exemplos

**Receitas:** Salário, Outras receitas.
**Despesas:** Moradia, Contas da casa (luz, gás, internet, telefone), Mercado, Alimentação fora, Transporte, Saúde, Educação, Lazer, Assinaturas, Compras, Presentes, Outros.

Para ver a lista a qualquer momento, envie `/categorias` ou pergunte: `quais são as categorias?`

**Criar e excluir categorias** (a lista é sua e vale para todos os meses):

- `criar categoria Pets` cria na hora (até 25 caracteres, sem dois-pontos).
- `excluir categoria Presentes` mostra um cartão com **Excluir categoria** e **Manter**; só o toque exclui. **Outros** não pode ser excluída.
- O histórico não muda: lançamentos e planos antigos mantêm o nome que tinham. Ao copiar um plano antigo com `/planejar`, linhas de categorias excluídas vêm junto; ajuste o plano depois.

## 5. Conferir o mês (`/resumo`)

O cartão mostra:

- **Saldo atual** em destaque (receitas − despesas realizadas), em vermelho se negativo.
- **Projeção até o fim do mês**, logo abaixo: saldo atual + o que ainda falta entrar − o que ainda falta sair do plano. O cartão mostra os dois valores que entram na conta ("falta entrar" e "falta sair").
  - O "falta" de cada linha do plano (categoria + natureza) é o planejado menos o realizado, nunca negativo: uma linha que passou do plano não devolve saldo.
  - Linhas sem plano contam só o que já foi lançado.
  - Assume que as receitas planejadas vão chegar. Sem plano preenchido, a projeção fica igual ao saldo atual (e some do cartão).
  - Só aparece no mês atual e nos futuros; em meses passados vale o saldo atual.
- Receitas realizadas e o plano, e o total de fixas e variáveis.
- **Uma barra por categoria** (as 7 maiores; o resto vira "Outras"):

| Cor | Significado |
| --- | --- |
| Azul | Dentro do planejado |
| Laranja | Despesa variável acima de 80% do planejado |
| Vermelho | Passou do planejado ("Acima em R$ X") |
| Verde | Despesa fixa que chegou ao valor previsto ("Em dia") |
| Sem barra | Categoria sem orçamento ("Sem orçamento definido") |

O cartão é organizado em painéis: o saldo no topo, **Receitas** e **Despesas** lado a lado, e um painel para **Fixas** e outro para **Variáveis**. Categorias com plano e **sem nenhum lançamento** se recolhem numa linha só ("Sem lançamentos (3)"), e as que pedem atenção (estouradas ou perto do limite) aparecem primeiro. Se houver categorias demais, as menores viram "Demais categorias (n)".

O botão **Ver detalhes**, embaixo do cartão, envia mais imagens com todas as categorias, inclusive receitas e categorias sem lançamento.

Só lançamentos **confirmados** entram na conta.

## 6. Resumão: a rotina do mês

| Quando | O que fazer |
| --- | --- |
| Dia 1 | `/planejar`: copie o mês anterior e ajuste (`mercado variável 1300`) |
| No dia a dia | Escreva `mercado 87,50` fale num áudio ou mande a foto da nota e toque em **Confirmar** |
| Quando quiser | `/resumo` mostra o saldo e uma barra por categoria |

Lembretes rápidos: fixa se repete todo mês e variável muda (diga na mensagem para forçar); verde, azul, laranja e vermelho significam em dia, dentro do plano, perto do limite e estourou; `/manual` abre o guia de novo.

## 7. Consultas em linguagem natural

Pergunte ao agente, por exemplo:

- `quanto gastei com mercado este mês?`
- `como está o orçamento de transporte?`
- `quanto sobrou este mês?`

Para ver o desenho completo, use `/resumo`.

## 8. Dúvidas comuns

| Situação | O que fazer |
| --- | --- |
| Registrei errado e já confirmei | Peça pelo chat: `cancela o mercado de 87,50`, toque em **Cancelar lançamento** e lance o valor certo. |
| Esqueci de confirmar | O lançamento fica pendente e não entra no resumo; envie de novo. |
| O bot não responde | Ele pode estar iniciando (a primeira resposta do dia demora alguns segundos). Aguarde e tente de novo. |
| "Usuário não cadastrado" | Envie o id mostrado ao administrador. |
| Mês errado no `/resumo` | Use `/resumo 2026-11` ou `/resumo 11/2026`. |

## 9. Privacidade

- Cada pessoa vê apenas os próprios dados; o código decide quem é você pelo seu id do Telegram, nunca o texto da mensagem.
- Não envie senhas ou números completos de cartão. Fotos de nota são lidas só para extrair os dados do lançamento, e áudios são transcritos para texto (o arquivo não é guardado).
