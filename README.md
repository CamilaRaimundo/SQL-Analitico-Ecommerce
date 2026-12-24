# SQL Analítico em E-commerce

[![CI](https://github.com/CamilaRaimundo/SQL-Analitico-Ecommerce/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/CamilaRaimundo/SQL-Analitico-Ecommerce/actions/workflows/ci.yml)

Parte do [Portfólio de Ciência de Dados](https://github.com/CamilaRaimundo/Portfolio-Ciencia-de-Dados) de Camila Pereira Raimundo. Site do projeto: [sql-analitico-ecommerce.vercel.app](https://sql-analitico-ecommerce.vercel.app).

Vinte e cinco consultas sobre dados de e-commerce brasileiro, do `SELECT`
básico à janela acumulada, com duas delas existindo só para mostrar o erro
que não dá erro. Escritas em PostgreSQL e portadas para T-SQL, e testadas nos
dois bancos de verdade, em contêiner.

> **Fonte:** Brazilian E-Commerce Public Dataset by Olist, no Kaggle.
> Licença CC BY-NC-SA 4.0, uso não comercial com atribuição.
> Os CSVs não são versionados aqui por causa do *share-alike* da licença e
> dos 120 MB. Veja [como baixar](#como-rodar).
> Os testes rodam contra uma base pequena com valores conhecidos.

![Índice serve para achar pouca coisa num monte de dado; para somar tudo, não adianta.](docs/resultado.png)

## O que este projeto tem de diferente

Quase todo portfólio de SQL mostra consultas que rodam. Este mostra duas
consultas que rodam, devolvem número redondo, e **estão erradas**:

**Consulta 18.** Juntar itens e pagamentos no mesmo `JOIN` faz o banco
produzir o produto cartesiano dentro de cada pedido. Na base de teste isso
infla a receita em **19,82%**: de R$ 1.110,00 para R$ 1.330,00. Nenhum erro
é levantado. Um relatório de receita inflado não parece quebrado, parece um
bom mês.

**Consulta 25.** Nesta base, `customer_id` muda a cada pedido, e quem
identifica a pessoa é `customer_unique_id`. Agrupando pelo campo errado, a
taxa de recompra dá **0%**; pelo certo, dá **20%**. Zero parece um número
legítimo, e alguém pode cancelar um programa de fidelidade com base nele.

## Arquitetura

```mermaid
flowchart LR
    A[25 arquivos .sql<br/>PostgreSQL] --> B[Executor]
    B --> C[DuckDB<br/>testes rápidos]
    B --> D[PostgreSQL 18<br/>testes de integração]
    T[25 arquivos .sql<br/>T-SQL] --> S[SQL Server 2022<br/>testes de integração]
    E[Base de teste<br/>8 pedidos] --> C
    F[Base em escala<br/>50 mil pedidos] --> D
    D --> G[EXPLAIN ANALYZE<br/>antes e depois]
    G --> H[docs/otimizacao.md]

    style A fill:#e8f0fe
    style H fill:#fff4e5
```

O centro do projeto são os arquivos `.sql`. O Python existe para executá-los
e comparar o resultado com o esperado.

## As 25 consultas

| # | Pergunta | Nível | Conceito principal |
| --- | --- | --- | --- |
| 01 | Quanto cada estado fatura? | básico | JOIN, GROUP BY |
| 02 | Qual o ticket médio por pedido? | básico | CTE, percentil |
| 03 | Como os pedidos se distribuem por status? | básico | window sem partição |
| 04 | Quais categorias vendem mais? | básico | LEFT JOIN, COALESCE |
| 05 | Quanto tempo leva a entrega? | básico | diferença de datas |
| 06 | Quantos pedidos atrasam, e quanto? | intermediário | CASE em agregação, HAVING |
| 07 | Como as pessoas pagam? | intermediário | agregação múltipla |
| 08 | Quem parcela mais compra mais? | intermediário | faixa por CASE |
| 09 | Quem são os maiores vendedores? | intermediário | RANK, PARTITION BY |
| 10 | Como a receita evolui mês a mês? | intermediário | LAG, média móvel |
| 11 | Produto mais vendido de cada categoria | avançado | ROW_NUMBER top-N |
| 12 | Quantos clientes compram de novo? | avançado | a armadilha do id |
| 13 | Como se comporta cada safra? | avançado | coorte |
| 14 | Segmentação RFM | avançado | NTILE, quintis |
| 15 | Atraso derruba a nota? | avançado | associação, não causa |
| 16 | Quanto o frete pesa sobre o preço? | intermediário | razão de somas |
| 17 | Vendedor de outro estado atrasa mais? | avançado | DISTINCT em granularidade |
| 18 | **O fan-out, medido** | avançado | o erro que não dá erro |
| 19 | Curva ABC de produtos | avançado | soma acumulada |
| 20 | Intervalo entre compras | avançado | LAG particionado |
| 21 | Concentração entre vendedores | avançado | acumulado e percentil |
| 22 | Em que dia e hora se compra? | intermediário | partes de data |
| 23 | Cliente sem pedido | intermediário | anti-join |
| 24 | Buraco de cadastro de categoria | básico | qualidade de dado |
| 25 | **O erro do customer_id, medido** | avançado | o erro que não dá erro |

## Otimização

Medida com `EXPLAIN ANALYZE` contra PostgreSQL 18.4, base de 50 mil pedidos
e 78.752 itens. O resultado completo está em
[docs/otimizacao.md](docs/otimizacao.md).

**O que foi medido, e o resultado é honesto:**

Nas doze consultas analíticas, o ganho com índice fica entre **-2,7% e
+3,2%**. Ou seja, praticamente nada. Elas são agregação sobre a base inteira,
e nesse caso varredura sequencial é mais rápida mesmo.

Nas quatro consultas pontuais, o ganho vai de **2,6x a 25,2x**:

| Consulta pontual | Sem índice | Com índice | Ganho |
| --- | ---: | ---: | ---: |
| Todos os pedidos de uma pessoa | 12,78 ms | 0,51 ms | **25,2x** |
| Itens de um produto | 8,70 ms | 0,47 ms | 18,5x |
| Buscar um pedido pelo cliente | 5,71 ms | 0,57 ms | 10,1x |
| Avaliações com nota 1 | 5,49 ms | 2,10 ms | 2,6x |

A conclusão prática: **índice serve para achar pouca coisa num monte de
dado; para somar tudo, não adianta.** Publicar o caso em que o índice não
ajudou vale mais que esconder, porque é o que mostra que a medição foi feita.

## Views

Três views que impedem o erro em vez de documentá-lo:

- `vw_pedido_consolidado` agrega itens, pagamentos e avaliações antes de
  juntar, então quem consumir não consegue cometer o fan-out da consulta 18.
- `vw_cliente` agrupa por `customer_unique_id`, então ninguém mais precisa
  lembrar do problema da consulta 25.
- `vw_receita_mensal` é construída sobre a primeira, para a regra de "o que é
  receita" morar num lugar só.

## SQL Server (T-SQL)

As 25 consultas também existem em T-SQL, em [`sql/tsql`](sql/tsql), com o
esquema próprio. Não é tradução feita na hora: são arquivos para abrir e rodar
no SQL Server, cada um com um comentário dizendo o que mudou e por quê.

O que mais mudou de um banco para o outro:

- **`TIMESTAMP` não é data no SQL Server.** É sinônimo de `ROWVERSION`. O DDL
  usa `DATETIME2(0)`.
- **`AVG` de coluna inteira devolve inteiro.** A média de itens por pedido
  viraria 1 em vez de 1,33. Toda média de inteiro converte para decimal antes.
- **`PERCENTILE_CONT` só existe como janela.** A mediana sai de uma CTE com
  `OVER ()`.
- **Sem `GROUP BY 1`.** A expressão calculada vem de um `CROSS APPLY` e é
  usada pelo nome no `SELECT`, no `GROUP BY` e no `ORDER BY`.
- **Diferença de datas** por `DATEDIFF_BIG(SECOND, ...)`, e não
  `DATEDIFF(DAY, ...)`, que conta meias-noites e não dias inteiros.
- **Dia da semana** por `(DATEPART(WEEKDAY, x) + @@DATEFIRST - 1) % 7`, que dá
  0 para domingo seja qual for o idioma do login.

O job `sqlserver` do CI sobe o SQL Server 2022 em contêiner, cria o esquema,
carrega a mesma base de teste e roda as 25. O resultado de cada uma é
comparado com o da versão PostgreSQL, e os números calculados à mão (receita,
ticket, fan-out de 19,82%, recompra de 20%) são conferidos de novo. Em 23
consultas o resultado bate valor a valor. Nas consultas 14 (RFM, com `NTILE`) e
21 (`ROW_NUMBER` sobre receita), há empate, e cada banco desempata do seu
jeito, sem nenhum dos dois estar errado. Nelas o teste confere colunas e
número de linhas.

## Como rodar

```bash
uv sync --all-groups

uv run sql-ecommerce listar-consultas       # as 25, com nível e pergunta
uv run sql-ecommerce rodar 18               # a do fan-out, na base de teste
uv run sql-ecommerce conferir               # roda as 25

# Com PostgreSQL de verdade
docker compose up -d
uv run sql-ecommerce preparar --pedidos 50000
uv run sql-ecommerce rodar 1 --postgres
uv run python scripts/medir_otimizacao.py

# Com SQL Server de verdade (precisa do ODBC Driver 18)
docker compose up -d sqlserver
uv run pytest -m sqlserver
```

Para usar o dataset real da Olist:

```bash
uv run python scripts/baixar_olist.py    # precisa de credencial do Kaggle
```

Sem credencial, o script explica onde baixar à mão. Os testes não dependem
desse download.

## Testes

**1.101 testes. A suíte com PostgreSQL tem 95,30% de cobertura de linha e de
ramo.**

| Tipo | Quantidade | O que verifica |
| --- | --- | --- |
| SQL | 626 | Cada consulta contra valor calculado à mão, as regras do conjunto e os arquivos T-SQL |
| Unitário | 263 | Executor, tradução, fixture, gerador em escala e medidor |
| Integração, PostgreSQL | 101 | As 25 no PostgreSQL real, views, índices, EXPLAIN |
| Integração, SQL Server | 86 | As 25 em T-SQL no SQL Server real, comparadas com a versão PostgreSQL |
| CLI | 25 | Os quatro comandos |

```bash
uv run pytest -m "not integration"                   # rápidos
docker compose up -d && uv run pytest -m "not sqlserver"
uv run pytest -m sqlserver                            # precisa do ODBC Driver 18
```

Quatro defeitos reais foram encontrados pelos testes:

1. **Ordenação não determinística na consulta 03.** Dois status com a mesma
   contagem saíam em ordem diferente no PostgreSQL e no DuckDB. Em relatório
   isso vira tabela que muda de ordem sem motivo.
2. **Erro de aritmética meu no valor esperado.** A soma das categorias dá
   R$ 1.000,00 e eu tinha escrito R$ 1.005,00. O teste pegou.
3. **Teste instável de desempenho.** Exigir ganho de tempo acima de 20%
   falhava uma vez a cada três execuções. A asserção virou a mudança de plano
   do otimizador, que é determinística.
4. **O medidor recusava todas as consultas.** A trava de segurança exigia que
   o texto começasse com `SELECT` ou `WITH`, e toda consulta do catálogo abre
   com o comentário da pergunta de negócio. Só apareceu quando a integração
   com PostgreSQL rodou pela primeira vez no CI. O comentário agora sai antes
   da conferência, que continua aceitando um único comando de leitura.

## Limitações

- A base de teste tem 8 pedidos. Ela serve para conferir resultado, não para
  medir desempenho; a de 50 mil existe para isso.
- As consultas são PostgreSQL, com a versão T-SQL em `sql/tsql`. Rodar no
  DuckDB exige tradução em dois pontos, documentada no executor e testada.
- A base em escala é sintética, com proporções do dataset real. Para rodar
  sobre o dado real da Olist, baixe pelo script.
- Dois bancos devolvem tipos diferentes para a mesma coluna: `NUMERIC` vira
  `Decimal` no PostgreSQL e `float` no DuckDB. O valor é o mesmo.

## Atribuição do dataset

Olist and André Sionek, *Brazilian E-Commerce Public Dataset by Olist*,
Kaggle, 2018. Licença CC BY-NC-SA 4.0.

## Autora

Camila Pereira Raimundo
[LinkedIn](https://www.linkedin.com/in/camila-pereira-raimundo) ·
[GitHub](https://github.com/CamilaRaimundo)
