# Guia de estudo do SQL Analítico

SQL é o que mais aparece em teste técnico de BI, e é onde a maioria dos
candidatos júnior trava. Este guia tem o que você precisa conseguir explicar,
e o que precisa saber escrever na hora, sem consultar.

## Parte 1. As cinco coisas que caem em entrevista

### 1. A diferença entre INNER e LEFT JOIN, com exemplo

Pergunta quase certa. A resposta decorada ("INNER traz só o que existe nos
dois") não impressiona. A resposta que impressiona é o exemplo concreto:

> "Na consulta 4 eu uso LEFT JOIN na tabela de tradução de categoria. Tem
> categoria sem tradução cadastrada. Com INNER ela sumiria do relatório sem
> nenhum aviso, e a soma das categorias deixaria de bater com o total. Com
> LEFT JOIN mais COALESCE ela aparece marcada como sem tradução, e o problema
> fica visível."

Abra a consulta 4 e veja. Depois troque para INNER e rode: a linha some.

### 2. Window function, e por que não dá para fazer com GROUP BY

Window function calcula sobre um conjunto de linhas **sem agrupar**. O
`GROUP BY` reduz dez linhas a uma; o `OVER()` mantém as dez e acrescenta uma
coluna.

O exemplo mais claro do projeto é a consulta 03:

```sql
ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS percentual
```

O `SUM(COUNT(*)) OVER ()` soma as contagens de todos os grupos. Sem window
function isso exigiria uma subconsulta calculando o total e um JOIN de volta.

Para treinar, saiba escrever de cabeça:
- `ROW_NUMBER() OVER (PARTITION BY x ORDER BY y)`: numera dentro do grupo
- `LAG(valor) OVER (ORDER BY data)`: valor da linha anterior
- `SUM(valor) OVER (ORDER BY data ROWS UNBOUNDED PRECEDING)`: acumulado

### 3. ROW_NUMBER, RANK e DENSE_RANK

Diferença que cai sempre. Com valores 100, 100, 90:

| Função | Resultado |
| --- | --- |
| `ROW_NUMBER()` | 1, 2, 3 |
| `RANK()` | 1, 1, 3 |
| `DENSE_RANK()` | 1, 1, 2 |

E saiba **quando usar cada uma**, que é a parte que diferencia:

- Consulta 09 usa `RANK` porque é ranking comercial: empate no faturamento
  deve ficar na mesma posição.
- Consulta 11 usa `ROW_NUMBER` porque quer exatamente um produto por
  categoria; com `RANK` um empate devolveria dois.

### 4. Quando o índice ajuda e quando não ajuda

Esta é a pergunta que separa júnior de pleno, e você tem o número medido:

> "Medi com EXPLAIN ANALYZE numa base de 50 mil pedidos. Nas consultas
> analíticas, que agregam a base inteira, o ganho ficou entre -2,7% e +3,2%,
> praticamente nada: o planejador faz varredura sequencial de qualquer jeito,
> porque ler tudo é mais rápido que pular de índice para tabela linha a
> linha. Nas consultas pontuais o ganho foi de 2,6 a 25 vezes. Índice serve
> para achar pouca coisa num monte de dado."

Isso é muito mais forte que "criei índices para melhorar o desempenho".

### 5. CTE contra subconsulta

`WITH` não é só estilo. Três razões concretas:

1. **Legibilidade.** A consulta 13 tem duas CTEs; escrita com subconsultas
   aninhadas seria ilegível.
2. **Reaproveitamento.** Uma CTE pode ser referenciada mais de uma vez.
3. **Recursão**, com `WITH RECURSIVE`, que subconsulta não faz.

Cuidado para não dizer que CTE é sempre mais rápida: no PostgreSQL moderno o
planejador costuma embutir a CTE, então o desempenho é parecido.

## Parte 2. Os dois erros que você precisa saber contar

São o que torna este projeto diferente de um exercício de SQL.

### O fan-out (consulta 18)

**O que é:** um pedido tem 3 itens e 2 pagamentos. Juntar as duas tabelas no
mesmo JOIN produz 3 × 2 = 6 linhas. Qualquer `SUM` fica multiplicado.

**Por que é perigoso:** não dá erro. A receita fica maior, e relatório com
receita maior não parece quebrado.

**Como contar numa entrevista:**

> "Medi o tamanho do erro: na minha base de teste, juntar item com pagamento
> inflava a receita em 19,8%. A forma certa é agregar cada tabela antes de
> juntar. Criei uma view que já faz isso, para quem consumir não conseguir
> cometer o erro."

**Como detectar na vida real:** se `COUNT(*)` depois do JOIN for maior que
`COUNT(DISTINCT chave)`, houve multiplicação.

### O identificador errado (consulta 25)

**O que é:** nesta base, `customer_id` é por pedido e `customer_unique_id` é
por pessoa.

**Por que é perigoso:** a taxa de recompra dá 0% em vez de 20%. Zero é um
número plausível.

**Como contar:**

> "É o tipo de erro que não levanta exceção: o SQL roda, devolve número
> redondo, e o número está errado. Deixei uma consulta no projeto que comete
> o erro de propósito ao lado da forma certa, para medir a diferença."

## Parte 3. O que fazer com as próprias mãos

### Passo 1: rodar e ler

```bash
uv run sql-ecommerce listar-consultas
uv run sql-ecommerce rodar 18
uv run sql-ecommerce rodar 25
```

Leia o comentário de cabeçalho de cada consulta antes de olhar o SQL. Ele
explica a decisão, e é ela que você vai contar numa entrevista.

### Passo 2: quebrar de propósito

A melhor forma de entender é estragar e ver o que acontece:

1. Na consulta 1, tire o `WHERE o.order_status = 'delivered'` e rode. Veja a
   receita subir com pedido cancelado dentro.
2. Na consulta 2, troque a CTE por `AVG(i.price + i.freight_value)` direto.
   O ticket cai de 185 para 138,75, porque passou a ser média de item.
3. Na consulta 11, troque `ROW_NUMBER` por `RANK` e veja categoria com dois
   produtos.

Rode os testes depois: eles vão falhar, e a mensagem diz exatamente o que
mudou. Depois desfaça.

### Passo 3: montar o banco de verdade

```bash
docker compose up -d
uv run sql-ecommerce preparar --pedidos 50000
uv run sql-ecommerce rodar 1 --postgres
```

### Passo 4: medir você mesma

```bash
uv run python scripts/medir_otimizacao.py --pedidos 50000
```

Abra `docs/otimizacao.md` e leia os planos. Procure por `Seq Scan` e
`Index Scan` e entenda qual apareceu em cada caso.

### Passo 5: escrever uma consulta sua

O exercício que mais ensina: escolha uma pergunta que não está nas 25 e
escreva a consulta. Sugestões:

- Qual vendedor tem a melhor nota média, entre os que têm pelo menos 20
  avaliações?
- Qual categoria tem o maior percentual de atraso?
- Qual o tempo médio entre a aprovação do pagamento e o envio?

Escreva o cabeçalho com a pergunta e a decisão, como nas outras, e crie um
teste comparando com um valor calculado à mão na base de teste.

## Parte 4. Teste técnico de SQL: como são

Pelo documento de mercado do projeto, o teste técnico de BI júnior costuma
ser Excel, SQL básico ou um case em Power BI. O de SQL normalmente é:

1. **Duas ou três tabelas** e cinco a oito perguntas, em uma hora.
2. Começa fácil (`SELECT` com filtro) e termina em `JOIN` com agregação.
3. A última costuma exigir subconsulta ou window function.

**O que eles avaliam além da resposta certa:**

- Você perguntou o que fazer com nulo? Com pedido cancelado?
- Nomeou as colunas de saída de forma legível?
- Formatou o SQL de forma que dá para ler?
- Comentou a decisão quando havia mais de um caminho?

Essas quatro coisas você já faz neste projeto. Numa prova, faça igual.

## Parte 5. O que estudar depois

1. **Plano de execução.** Saber ler `EXPLAIN` separa quem escreve SQL de quem
   entende SQL. Comece pelos planos já gerados em `docs/otimizacao.md`.
2. **Modelagem dimensional.** Os capítulos 1 e 2 do Kimball. O MIS de Recuperação de Crédito usa modelo
   estrela e fica muito mais fácil depois.
3. **Window functions além do básico:** `FIRST_VALUE`, `NTH_VALUE`, e frames
   com `RANGE` em vez de `ROWS`.
4. **SQL para Análise de Dados**, da Cathy Tanimura, que está na trilha de
   estudos do projeto. O capítulo de coorte conversa direto com a consulta 13.
