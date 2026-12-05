# P3. SQL analítico e otimização

[![CI](https://github.com/CamilaRaimundo/p3-sql-analitico-ecommerce/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/CamilaRaimundo/p3-sql-analitico-ecommerce/actions/workflows/ci.yml)

Parte do [portfólio de BI e ciência de dados](https://github.com/CamilaRaimundo/portfolio-dados) de Camila Pereira Raimundo. Página do projeto no site: [camila-raimundo.vercel.app/p3](https://camila-raimundo.vercel.app/p3).

Vinte e cinco consultas sobre dados de e-commerce brasileiro, do `SELECT`
básico à janela acumulada, com duas delas existindo só para mostrar o erro
que não dá erro.

> **Fonte:** Brazilian E-Commerce Public Dataset by Olist, no Kaggle.
> Licença CC BY-NC-SA 4.0, uso não comercial com atribuição.
> Os CSVs não são versionados aqui por causa do *share-alike* da licença e
> dos 120 MB. Veja [como baixar](#como-rodar).
> Os testes rodam contra uma base pequena com valores conhecidos.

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

## Como rodar

```bash
uv sync --all-groups

uv run p3 listar-consultas       # as 25, com nível e pergunta
uv run p3 rodar 18               # a do fan-out, na base de teste
uv run p3 conferir               # roda as 25

# Com PostgreSQL de verdade
docker compose up -d
uv run p3 preparar --pedidos 50000
uv run p3 rodar 1 --postgres
uv run python scripts/medir_otimizacao.py
```

Para usar o dataset real da Olist:

```bash
uv run python scripts/baixar_olist.py    # precisa de credencial do Kaggle
```

Sem credencial, o script explica onde baixar à mão. Os testes não dependem
desse download.

## Testes

**874 testes, 96% de cobertura de linha e de ramo.**

| Tipo | Quantidade | O que verifica |
| --- | --- | --- |
| SQL | 491 | Cada consulta contra valor calculado à mão, e as regras do conjunto |
| Unitário | 257 | Executor, tradução, fixture e gerador em escala |
| Integração | 101 | As 25 no PostgreSQL real, views, índices, EXPLAIN |
| CLI | 25 | Os quatro comandos |

```bash
uv run pytest -m "not integration"   # rápidos
docker compose up -d && uv run pytest
```

Três defeitos reais foram encontrados pelos testes:

1. **Ordenação não determinística na consulta 03.** Dois status com a mesma
   contagem saíam em ordem diferente no PostgreSQL e no DuckDB. Em relatório
   isso vira tabela que muda de ordem sem motivo.
2. **Erro de aritmética meu no valor esperado.** A soma das categorias dá
   R$ 1.000,00 e eu tinha escrito R$ 1.005,00. O teste pegou.
3. **Teste instável de desempenho.** Exigir ganho de tempo acima de 20%
   falhava uma vez a cada três execuções. A asserção virou a mudança de plano
   do otimizador, que é determinística.

## Limitações

- A base de teste tem 8 pedidos. Ela serve para conferir resultado, não para
  medir desempenho; a de 50 mil existe para isso.
- As consultas são PostgreSQL. Rodar no DuckDB exige tradução em dois pontos,
  documentada no executor e testada.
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
