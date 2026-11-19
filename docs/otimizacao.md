# Otimizacao: o que os indices mudaram, medido

Medido em 16/10/2026 contra PostgreSQL 18.4. com base de **50.000 pedidos** e **78.752 itens**.

## Como foi medido

Tres cuidados que separam medicao honesta de numero bonito:

1. **EXPLAIN ANALYZE, nao EXPLAIN.** O primeiro executa a consulta e
   devolve o tempo real; o segundo devolve a estimativa do planejador.
   Reportar estimativa como medicao e o erro mais comum nesse tipo de
   comparacao.
2. **Cinco execucoes, descartando a primeira.** A primeira sofre com
   cache frio e sai mais lenta sem dizer nada sobre o indice. O numero
   reportado e a mediana das quatro restantes.
3. **ANALYZE antes de medir.** Sem atualizar a estatistica, o
   planejador decide com a estimativa antiga e pode ignorar o indice
   recem-criado. Esquecer esse passo e o motivo mais comum de
   "criei o indice e nao mudou nada".

## Resultado

| # | Consulta | Sem indice (ms) | Com indice (ms) | Ganho | Plano mudou? |
| --- | --- | ---: | ---: | ---: | --- |
| 01 | receita por estado | 302.9 | 304.8 | -0.6% | nao |
| 04 | top categorias | 265.4 | 272.6 | -2.7% | nao |
| 06 | atraso na entrega | 68.7 | 68.4 | +0.4% | nao |
| 09 | ranking de vendedores | 260.5 | 259.3 | +0.4% | nao |
| 10 | receita mensal com variacao | 227.0 | 219.8 | +3.2% | nao |
| 12 | recompra | 224.4 | 229.2 | -2.1% | nao |
| 13 | coorte mensal | 445.0 | 439.9 | +1.1% | nao |
| 14 | rfm | 460.4 | 446.3 | +3.1% | nao |
| 16 | frete sobre preco | 158.2 | 160.8 | -1.7% | nao |
| 19 | curva abc | 87.2 | 85.6 | +1.8% | nao |
| 21 | concentracao de vendedores | 77.4 | 75.3 | +2.7% | nao |
| 25 | erro do customer id | 176.2 | 179.2 | -1.7% | sim, passou a usar indice |

## Leitura

**Maior ganho:** consulta 10 (receita mensal com variacao), +3.2%, 1.03 vez mais rapida.

**Menor ganho:** consulta 04 (top categorias), -2.7%.

Nenhuma consulta ficou mais lenta de forma relevante nesta base.

## O outro lado: consulta pontual

As doze consultas acima sao agregacao sobre a base inteira, e por isso
quase nenhuma ganha com indice. Esse resultado e verdadeiro, mas
sozinho daria a impressao errada de que indice nao serve para nada.

As quatro abaixo sao o contraste: consulta seletiva, que le poucas
linhas de uma tabela grande. E nelas que o indice muda o jogo.

| Consulta pontual | Sem indice (ms) | Com indice (ms) | Ganho | Vezes mais rapida |
| --- | ---: | ---: | ---: | ---: |
| avaliacoes com nota 1 | 5.49 | 2.10 | +61.8% | 2.6x |
| buscar um pedido pelo cliente | 5.71 | 0.57 | +90.1% | 10.1x |
| itens de um produto | 8.70 | 0.47 | +94.6% | 18.5x |
| todos os pedidos de uma pessoa | 12.78 | 0.51 | +96.0% | 25.2x |

**Maior ganho:** 25.2 vezes mais rapida, de 12.78 ms para 0.51 ms.

A conclusao pratica, que vale para qualquer base: **indice serve para
achar pouca coisa num monte de dado.** Para somar tudo, nao adianta.

## O que indice nao resolve

- Agregacao que percorre a tabela inteira. Somar a receita de todos os
  pedidos entregues le 97% das linhas, e varredura sequencial e mais
  rapida que pular de indice para tabela linha a linha.
- Funcao sobre a coluna no WHERE. `DATE_TRUNC('month', data)` nao usa
  indice comum na coluna `data`, porque o banco nao sabe que a funcao
  preserva a ordem. Por isso existe um indice sobre a expressao.
- Escrita. Todo indice e atualizado a cada INSERT e UPDATE, entao
  indice demais atrasa a carga.

## Planos

### Consulta 01: receita por estado

Sem indice:

```
Sort  (cost=14888.92..14888.95 rows=10 width=107) (actual time=287.397..287.401 rows=10.00 loops=1)
  Sort Key: (round(sum((i.price + i.freight_value)), 2)) DESC
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=1974, temp read=365 written=366
  ->  GroupAggregate  (cost=13551.61..14888.76 rows=10 width=107) (actual time=227.795..287.378 rows=10.00 loops=1)
        Group Key: c.customer_state
        Buffers: shared hit=1974, temp read=365 written=366
        ->  Sort  (cost=13551.61..13742.60 rows=76394 width=27) (actual time=225.933..243.061 rows=76407.00 loops=1)
              Sort Key: c.customer_state, o.order_id
              Sort Method: external merge  Disk: 2920kB
              Buffers: shared hit=1974, temp read=365 written=366
              ->  Hash Join  (cost=3435.29..5525.11 rows=76394 width=27) (actual time=31.798..100.222 rows=76407.00 loops=1)
                    Hash Cond: ((o.customer_id)::text = (c.customer_id)::text)
                    Buffers: shared hit=1974
                    ->  Hash Join  (cost=1893.29..3782.55 rows=76394 width=36) (actual time=18.748..60.063 rows=76407.00 loops=1)
                          Hash Cond: ((i.order_id)::text = (o.order_id)::text)
                          Buffers: shared hit=1557
                          ->  Seq Scan on olist_order_items i  (cost=0.00..1682.52 rows=78752 width=24) (actual time=0.019..6.170 rows=78752.00 loops=1)
                                Buffers: shared hit=895
                       
```

Com indice:

```
Sort  (cost=14896.96..14896.98 rows=10 width=107) (actual time=300.173..300.176 rows=10.00 loops=1)
  Sort Key: (round(sum((i.price + i.freight_value)), 2)) DESC
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=1974, temp read=365 written=366
  ->  GroupAggregate  (cost=13558.44..14896.79 rows=10 width=107) (actual time=239.418..300.156 rows=10.00 loops=1)
        Group Key: c.customer_state
        Buffers: shared hit=1974, temp read=365 written=366
        ->  Sort  (cost=13558.44..13749.59 rows=76463 width=27) (actual time=237.550..254.445 rows=76407.00 loops=1)
              Sort Key: c.customer_state, o.order_id
              Sort Method: external merge  Disk: 2920kB
              Buffers: shared hit=1974, temp read=365 written=366
              ->  Hash Join  (cost=3435.84..5525.84 rows=76463 width=27) (actual time=35.329..104.486 rows=76407.00 loops=1)
                    Hash Cond: ((o.customer_id)::text = (c.customer_id)::text)
                    Buffers: shared hit=1974
                    ->  Hash Join  (cost=1893.84..3783.10 rows=76463 width=36) (actual time=19.750..61.649 rows=76407.00 loops=1)
                          Hash Cond: ((i.order_id)::text = (o.order_id)::text)
                          Buffers: shared hit=1557
                          ->  Seq Scan on olist_order_items i  (cost=0.00..1682.52 rows=78752 width=24) (actual time=0.024..5.464 rows=78752.00 loops=1)
                                Buffers: shared hit=895
                       
```

### Consulta 04: top categorias

Sem indice:

```
Sort  (cost=14144.31..14144.56 rows=100 width=112) (actual time=259.533..259.537 rows=11.00 loops=1)
  Sort Key: (round(sum(i.price), 2)) DESC
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=1594, temp read=423 written=424
  ->  GroupAggregate  (cost=13184.06..14140.98 rows=100 width=112) (actual time=221.625..259.512 rows=11.00 loops=1)
        Group Key: (COALESCE(t.product_category_name_english, p.product_category_name, 'sem categoria'::character varying))
        Buffers: shared hit=1594, temp read=423 written=424
        ->  Sort  (cost=13184.06..13375.04 rows=76394 width=50) (actual time=218.067..233.282 rows=76407.00 loops=1)
              Sort Key: (COALESCE(t.product_category_name_english, p.product_category_name, 'sem categoria'::character varying)), i.order_id
              Sort Method: external merge  Disk: 3384kB
              Buffers: shared hit=1594, temp read=423 written=424
              ->  Hash Left Join  (cost=2005.50..4373.56 rows=76394 width=50) (actual time=16.639..96.572 rows=76407.00 loops=1)
                    Hash Cond: ((p.product_category_name)::text = (t.product_category_name)::text)
                    Buffers: shared hit=1594
                    ->  Hash Join  (cost=2004.28..4094.34 rows=76394 width=34) (actual time=16.613..76.368 rows=76407.00 loops=1)
                          Hash Cond: ((i.product_id)::text = (p.product_id)::text)
                          Buffers: shared hit=1593
                          ->  Hash Join  (cost
```

Com indice:

```
Sort  (cost=14152.25..14152.50 rows=100 width=112) (actual time=259.570..259.575 rows=11.00 loops=1)
  Sort Key: (round(sum(i.price), 2)) DESC
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=1594, temp read=423 written=424
  ->  GroupAggregate  (cost=13191.14..14148.93 rows=100 width=112) (actual time=222.524..259.555 rows=11.00 loops=1)
        Group Key: (COALESCE(t.product_category_name_english, p.product_category_name, 'sem categoria'::character varying))
        Buffers: shared hit=1594, temp read=423 written=424
        ->  Sort  (cost=13191.14..13382.30 rows=76463 width=50) (actual time=219.178..234.032 rows=76407.00 loops=1)
              Sort Key: (COALESCE(t.product_category_name_english, p.product_category_name, 'sem categoria'::character varying)), i.order_id
              Sort Method: external merge  Disk: 3384kB
              Buffers: shared hit=1594, temp read=423 written=424
              ->  Hash Left Join  (cost=2006.05..4374.55 rows=76463 width=50) (actual time=16.002..95.680 rows=76407.00 loops=1)
                    Hash Cond: ((p.product_category_name)::text = (t.product_category_name)::text)
                    Buffers: shared hit=1594
                    ->  Hash Join  (cost=2004.83..4095.07 rows=76463 width=34) (actual time=15.970..75.445 rows=76407.00 loops=1)
                          Hash Cond: ((i.product_id)::text = (p.product_id)::text)
                          Buffers: shared hit=1593
                          ->  Hash Join  (cost
```

### Consulta 06: atraso na entrega

Sem indice:

```
Sort  (cost=4011.39..4011.39 rows=3 width=83) (actual time=66.933..66.935 rows=10.00 loops=1)
  Sort Key: (round(((100.0 * (sum(CASE WHEN (o.order_delivered_customer_date > o.order_estimated_delivery_date) THEN 1 ELSE 0 END))::numeric) / (count(*))::numeric), 2)) DESC
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=1079
  ->  HashAggregate  (cost=4011.17..4011.36 rows=3 width=83) (actual time=66.904..66.920 rows=10.00 loops=1)
        Group Key: c.customer_state
        Filter: (count(*) >= 10)
        Batches: 1  Memory Usage: 32kB
        Buffers: shared hit=1079
        ->  Hash Join  (cost=1542.00..2952.52 rows=47051 width=19) (actual time=13.977..41.412 rows=48526.00 loops=1)
              Hash Cond: ((o.customer_id)::text = (c.customer_id)::text)
              Buffers: shared hit=1079
              ->  Seq Scan on olist_orders o  (cost=0.00..1287.00 rows=47051 width=28) (actual time=0.014..10.315 rows=48526.00 loops=1)
                    Filter: ((order_delivered_customer_date IS NOT NULL) AND ((order_status)::text = 'delivered'::text))
                    Rows Removed by Filter: 1474
                    Buffers: shared hit=662
              ->  Hash  (cost=917.00..917.00 rows=50000 width=15) (actual time=13.859..13.859 rows=50000.00 loops=1)
                    Buckets: 65536  Batches: 1  Memory Usage: 2807kB
                    Buffers: shared hit=417
                    ->  Seq Scan on olist_customers c  (cost=0.00..917.00 rows=50000 width=15) (actual t
```

Com indice:

```
Sort  (cost=4013.52..4013.53 rows=3 width=83) (actual time=65.812..65.814 rows=10.00 loops=1)
  Sort Key: (round(((100.0 * (sum(CASE WHEN (o.order_delivered_customer_date > o.order_estimated_delivery_date) THEN 1 ELSE 0 END))::numeric) / (count(*))::numeric), 2)) DESC
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=1079
  ->  HashAggregate  (cost=4013.30..4013.50 rows=3 width=83) (actual time=65.793..65.804 rows=10.00 loops=1)
        Group Key: c.customer_state
        Filter: (count(*) >= 10)
        Batches: 1  Memory Usage: 32kB
        Buffers: shared hit=1079
        ->  Hash Join  (cost=1542.00..2952.74 rows=47136 width=19) (actual time=12.723..39.994 rows=48526.00 loops=1)
              Hash Cond: ((o.customer_id)::text = (c.customer_id)::text)
              Buffers: shared hit=1079
              ->  Seq Scan on olist_orders o  (cost=0.00..1287.00 rows=47136 width=28) (actual time=0.013..10.312 rows=48526.00 loops=1)
                    Filter: ((order_delivered_customer_date IS NOT NULL) AND ((order_status)::text = 'delivered'::text))
                    Rows Removed by Filter: 1474
                    Buffers: shared hit=662
              ->  Hash  (cost=917.00..917.00 rows=50000 width=15) (actual time=12.679..12.679 rows=50000.00 loops=1)
                    Buckets: 65536  Batches: 1  Memory Usage: 2807kB
                    Buffers: shared hit=417
                    ->  Seq Scan on olist_customers c  (cost=0.00..917.00 rows=50000 width=15) (actual t
```

### Consulta 09: ranking de vendedores

Sem indice:

```
Sort  (cost=17727.98..17769.63 rows=16660 width=133) (actual time=249.109..249.172 rows=1666.00 loops=1)
  Sort Key: (round((sum(i.price)), 2)) DESC
  Sort Method: quicksort  Memory: 179kB
  Buffers: shared hit=1570, temp read=394 written=395
  ->  WindowAgg  (cost=16393.14..16559.78 rows=16660 width=133) (actual time=247.380..248.498 rows=1666.00 loops=1)
        Window: w3 AS ()
        Storage: Memory  Maximum Storage: 134kB
        Buffers: shared hit=1570, temp read=394 written=395
        ->  WindowAgg  (cost=15851.75..16184.93 rows=16660 width=69) (actual time=245.429..246.730 rows=1666.00 loops=1)
              Window: w2 AS (PARTITION BY s.seller_state ORDER BY (sum(i.price)) ROWS UNBOUNDED PRECEDING)
              Storage: Memory  Maximum Storage: 17kB
              Buffers: shared hit=1570, temp read=394 written=395
              ->  Sort  (cost=15851.73..15893.38 rows=16660 width=61) (actual time=245.427..245.522 rows=1666.00 loops=1)
                    Sort Key: s.seller_state, (sum(i.price)) DESC
                    Sort Method: quicksort  Memory: 140kB
                    Buffers: shared hit=1570, temp read=394 written=395
                    ->  WindowAgg  (cost=14391.99..14683.52 rows=16660 width=61) (actual time=241.543..242.657 rows=1666.00 loops=1)
                          Window: w1 AS (ORDER BY (sum(i.price)) ROWS UNBOUNDED PRECEDING)
                          Storage: Memory  Maximum Storage: 17kB
                          Buffers: shared hit=1570, te
```

Com indice:

```
Sort  (cost=17735.67..17777.32 rows=16660 width=133) (actual time=247.301..247.364 rows=1666.00 loops=1)
  Sort Key: (round((sum(i.price)), 2)) DESC
  Sort Method: quicksort  Memory: 179kB
  Buffers: shared hit=1570, temp read=394 written=395
  ->  WindowAgg  (cost=16400.83..16567.46 rows=16660 width=133) (actual time=245.607..246.697 rows=1666.00 loops=1)
        Window: w3 AS ()
        Storage: Memory  Maximum Storage: 134kB
        Buffers: shared hit=1570, temp read=394 written=395
        ->  WindowAgg  (cost=15859.43..16192.61 rows=16660 width=69) (actual time=243.150..244.796 rows=1666.00 loops=1)
              Window: w2 AS (PARTITION BY s.seller_state ORDER BY (sum(i.price)) ROWS UNBOUNDED PRECEDING)
              Storage: Memory  Maximum Storage: 17kB
              Buffers: shared hit=1570, temp read=394 written=395
              ->  Sort  (cost=15859.41..15901.06 rows=16660 width=61) (actual time=243.147..243.260 rows=1666.00 loops=1)
                    Sort Key: s.seller_state, (sum(i.price)) DESC
                    Sort Method: quicksort  Memory: 140kB
                    Buffers: shared hit=1570, temp read=394 written=395
                    ->  WindowAgg  (cost=14399.67..14691.21 rows=16660 width=61) (actual time=237.475..239.046 rows=1666.00 loops=1)
                          Window: w1 AS (ORDER BY (sum(i.price)) ROWS UNBOUNDED PRECEDING)
                          Storage: Memory  Maximum Storage: 17kB
                          Buffers: shared hit=1570, te
```

### Consulta 10: receita mensal com variacao

Sem indice:

```
WindowAgg  (cost=12191.15..16562.00 rows=47118 width=172) (actual time=173.907..216.424 rows=24.00 loops=1)
  Window: w2 AS (ORDER BY ((date_trunc('month'::text, o.order_purchase_timestamp))::date) ROWS BETWEEN '2'::bigint PRECEDING AND CURRENT ROW)
  Storage: Memory  Maximum Storage: 17kB
  Buffers: shared hit=1557, temp read=374 written=375
  ->  WindowAgg  (cost=12191.08..14677.28 rows=47118 width=76) (actual time=172.107..216.290 rows=24.00 loops=1)
        Window: w1 AS (ORDER BY ((date_trunc('month'::text, o.order_purchase_timestamp))::date))
        Storage: Memory  Maximum Storage: 17kB
        Buffers: shared hit=1557, temp read=374 written=375
        ->  GroupAggregate  (cost=12191.02..13970.51 rows=47118 width=44) (actual time=170.483..216.230 rows=24.00 loops=1)
              Group Key: ((date_trunc('month'::text, o.order_purchase_timestamp))::date)
              Buffers: shared hit=1557, temp read=374 written=375
              ->  Sort  (cost=12191.02..12382.01 rows=76394 width=28) (actual time=168.734..184.739 rows=76407.00 loops=1)
                    Sort Key: ((date_trunc('month'::text, o.order_purchase_timestamp))::date), o.order_id
                    Sort Method: external merge  Disk: 2992kB
                    Buffers: shared hit=1557, temp read=374 written=375
                    ->  Hash Join  (cost=1893.29..4164.52 rows=76394 width=28) (actual time=18.856..61.838 rows=76407.00 loops=1)
                          Hash Cond: ((i.order_id)::text = (o.orde
```

Com indice:

```
WindowAgg  (cost=12198.13..16569.64 rows=47115 width=172) (actual time=173.743..215.299 rows=24.00 loops=1)
  Window: w2 AS (ORDER BY ((date_trunc('month'::text, o.order_purchase_timestamp))::date) ROWS BETWEEN '2'::bigint PRECEDING AND CURRENT ROW)
  Storage: Memory  Maximum Storage: 17kB
  Buffers: shared hit=1557, temp read=374 written=375
  ->  WindowAgg  (cost=12198.07..14685.04 rows=47115 width=76) (actual time=171.273..215.145 rows=24.00 loops=1)
        Window: w1 AS (ORDER BY ((date_trunc('month'::text, o.order_purchase_timestamp))::date))
        Storage: Memory  Maximum Storage: 17kB
        Buffers: shared hit=1557, temp read=374 written=375
        ->  GroupAggregate  (cost=12198.01..13978.31 rows=47115 width=44) (actual time=169.652..215.085 rows=24.00 loops=1)
              Group Key: ((date_trunc('month'::text, o.order_purchase_timestamp))::date)
              Buffers: shared hit=1557, temp read=374 written=375
              ->  Sort  (cost=12198.01..12389.17 rows=76463 width=28) (actual time=167.899..183.850 rows=76407.00 loops=1)
                    Sort Key: ((date_trunc('month'::text, o.order_purchase_timestamp))::date), o.order_id
                    Sort Method: external merge  Disk: 2992kB
                    Buffers: shared hit=1557, temp read=374 written=375
                    ->  Hash Join  (cost=1893.84..4165.42 rows=76463 width=28) (actual time=20.272..63.407 rows=76407.00 loops=1)
                          Hash Cond: ((i.order_id)::text = (o.orde
```

### Consulta 12: recompra

Sem indice:

```
Aggregate  (cost=16666.31..16666.34 rows=1 width=144) (actual time=211.702..211.706 rows=1.00 loops=1)
  Buffers: shared hit=1974, temp read=449 written=450
  ->  GroupAggregate  (cost=13810.61..15359.52 rows=47519 width=52) (actual time=122.225..196.843 rows=47081.00 loops=1)
        Group Key: c.customer_unique_id
        Buffers: shared hit=1974, temp read=449 written=450
        ->  Sort  (cost=13810.61..14001.60 rows=76394 width=36) (actual time=122.214..133.851 rows=76407.00 loops=1)
              Sort Key: c.customer_unique_id, o.order_id
              Sort Method: external merge  Disk: 3592kB
              Buffers: shared hit=1974, temp read=449 written=450
              ->  Hash Join  (cost=3435.29..5525.11 rows=76394 width=36) (actual time=32.444..97.289 rows=76407.00 loops=1)
                    Hash Cond: ((o.customer_id)::text = (c.customer_id)::text)
                    Buffers: shared hit=1974
                    ->  Hash Join  (cost=1893.29..3782.55 rows=76394 width=36) (actual time=17.077..55.789 rows=76407.00 loops=1)
                          Hash Cond: ((i.order_id)::text = (o.order_id)::text)
                          Buffers: shared hit=1557
                          ->  Seq Scan on olist_order_items i  (cost=0.00..1682.52 rows=78752 width=24) (actual time=0.025..5.144 rows=78752.00 loops=1)
                                Buffers: shared hit=895
                          ->  Hash  (cost=1287.00..1287.00 rows=48503 width=24) (actual time=16.957..16.958 r
```

Com indice:

```
Aggregate  (cost=16677.81..16677.85 rows=1 width=144) (actual time=217.018..217.021 rows=1.00 loops=1)
  Buffers: shared hit=1974, temp read=449 written=450
  ->  GroupAggregate  (cost=13820.94..15370.81 rows=47527 width=52) (actual time=129.503..202.685 rows=47081.00 loops=1)
        Group Key: c.customer_unique_id
        Buffers: shared hit=1974, temp read=449 written=450
        ->  Sort  (cost=13820.94..14012.09 rows=76463 width=36) (actual time=129.490..140.972 rows=76407.00 loops=1)
              Sort Key: c.customer_unique_id, o.order_id
              Sort Method: external merge  Disk: 3592kB
              Buffers: shared hit=1974, temp read=449 written=450
              ->  Hash Join  (cost=3435.84..5525.84 rows=76463 width=36) (actual time=31.982..99.868 rows=76407.00 loops=1)
                    Hash Cond: ((o.customer_id)::text = (c.customer_id)::text)
                    Buffers: shared hit=1974
                    ->  Hash Join  (cost=1893.84..3783.10 rows=76463 width=36) (actual time=17.911..58.475 rows=76407.00 loops=1)
                          Hash Cond: ((i.order_id)::text = (o.order_id)::text)
                          Buffers: shared hit=1557
                          ->  Seq Scan on olist_order_items i  (cost=0.00..1682.52 rows=78752 width=24) (actual time=0.026..5.316 rows=78752.00 loops=1)
                                Buffers: shared hit=895
                          ->  Hash  (cost=1287.00..1287.00 rows=48547 width=24) (actual time=17.775..17.775 r
```

### Consulta 13: coorte mensal

Sem indice:

```
GroupAggregate  (cost=31617.14..34272.07 rows=40000 width=48) (actual time=406.623..425.543 rows=47.00 loops=1)
  Group Key: p.safra, ((((EXTRACT(year FROM age((((date_trunc('month'::text, o.order_purchase_timestamp))::date))::timestamp with time zone, (p.safra)::timestamp with time zone)) * '12'::numeric) + EXTRACT(month FROM age((((date_trunc('month'::text, o.order_purchase_timestamp))::date))::timestamp with time zone, (p.safra)::timestamp with time zone))))::integer)
  Buffers: shared hit=3053, temp read=266 written=616
  ->  Sort  (cost=31617.14..31808.13 rows=76394 width=52) (actual time=405.466..409.212 rows=47104.00 loops=1)
        Sort Key: p.safra, ((((EXTRACT(year FROM age((((date_trunc('month'::text, o.order_purchase_timestamp))::date))::timestamp with time zone, (p.safra)::timestamp with time zone)) * '12'::numeric) + EXTRACT(month FROM age((((date_trunc('month'::text, o.order_purchase_timestamp))::date))::timestamp with time zone, (p.safra)::timestamp with time zone))))::integer), c.customer_unique_id
        Sort Method: quicksort  Memory: 3574kB
        Buffers: shared hit=3053, temp read=266 written=616
        ->  Hash Join  (cost=17359.97..22806.64 rows=76394 width=52) (actual time=239.703..363.906 rows=47104.00 loops=1)
              Hash Cond: ((c.customer_unique_id)::text = (p.pessoa)::text)
              Buffers: shared hit=3053, temp read=266 written=616
              ->  HashAggregate  (cost=12376.70..14758.04 rows=76394 width=48) (actual time=163.51
```

Com indice:

```
GroupAggregate  (cost=31635.80..34291.59 rows=40000 width=48) (actual time=408.384..426.490 rows=47.00 loops=1)
  Group Key: p.safra, ((((EXTRACT(year FROM age((((date_trunc('month'::text, o.order_purchase_timestamp))::date))::timestamp with time zone, (p.safra)::timestamp with time zone)) * '12'::numeric) + EXTRACT(month FROM age((((date_trunc('month'::text, o.order_purchase_timestamp))::date))::timestamp with time zone, (p.safra)::timestamp with time zone))))::integer)
  Buffers: shared hit=3053, temp read=266 written=616
  ->  Sort  (cost=31635.80..31826.96 rows=76463 width=52) (actual time=407.298..411.224 rows=47104.00 loops=1)
        Sort Key: p.safra, ((((EXTRACT(year FROM age((((date_trunc('month'::text, o.order_purchase_timestamp))::date))::timestamp with time zone, (p.safra)::timestamp with time zone)) * '12'::numeric) + EXTRACT(month FROM age((((date_trunc('month'::text, o.order_purchase_timestamp))::date))::timestamp with time zone, (p.safra)::timestamp with time zone))))::integer), c.customer_unique_id
        Sort Method: quicksort  Memory: 3574kB
        Buffers: shared hit=3053, temp read=266 written=616
        ->  Hash Join  (cost=17367.61..22819.21 rows=76463 width=52) (actual time=241.503..367.031 rows=47104.00 loops=1)
              Hash Cond: ((c.customer_unique_id)::text = (p.pessoa)::text)
              Buffers: shared hit=3053, temp read=266 written=616
              ->  HashAggregate  (cost=12383.62..14767.11 rows=76463 width=48) (actual time=161.87
```

### Consulta 14: rfm

Sem indice:

```
Sort  (cost=53670.34..53789.14 rows=47519 width=202) (actual time=439.717..447.811 rows=47081.00 loops=1)
  Sort Key: (round(scores.valor, 2)) DESC
  Sort Method: external merge  Disk: 3176kB
  Buffers: shared hit=1974, temp read=958 written=960
  CTE base
    ->  GroupAggregate  (cost=14073.11..15813.01 rows=47519 width=60) (actual time=131.245..218.590 rows=47081.00 loops=1)
          Group Key: c.customer_unique_id
          Buffers: shared hit=1974, temp read=561 written=562
          ->  Sort  (cost=14073.11..14264.10 rows=76394 width=44) (actual time=131.233..143.960 rows=76407.00 loops=1)
                Sort Key: c.customer_unique_id, o.order_id
                Sort Method: external merge  Disk: 4488kB
                Buffers: shared hit=1974, temp read=561 written=562
                ->  Hash Join  (cost=3435.29..5525.11 rows=76394 width=44) (actual time=34.512..100.406 rows=76407.00 loops=1)
                      Hash Cond: ((o.customer_id)::text = (c.customer_id)::text)
                      Buffers: shared hit=1974
                      ->  Hash Join  (cost=1893.29..3782.55 rows=76394 width=44) (actual time=22.321..61.596 rows=76407.00 loops=1)
                            Hash Cond: ((i.order_id)::text = (o.order_id)::text)
                            Buffers: shared hit=1557
                            ->  Seq Scan on olist_order_items i  (cost=0.00..1682.52 rows=78752 width=24) (actual time=0.020..5.144 rows=78752.00 loops=1)
                                  Bu
```

Com indice:

```
Sort  (cost=53686.00..53804.82 rows=47527 width=202) (actual time=424.072..434.188 rows=47081.00 loops=1)
  Sort Key: (round(scores.valor, 2)) DESC
  Sort Method: external merge  Disk: 3176kB
  Buffers: shared hit=1974, temp read=958 written=960
  CTE base
    ->  GroupAggregate  (cost=14083.44..15824.47 rows=47527 width=60) (actual time=126.418..207.859 rows=47081.00 loops=1)
          Group Key: c.customer_unique_id
          Buffers: shared hit=1974, temp read=561 written=562
          ->  Sort  (cost=14083.44..14274.59 rows=76463 width=44) (actual time=126.401..138.255 rows=76407.00 loops=1)
                Sort Key: c.customer_unique_id, o.order_id
                Sort Method: external merge  Disk: 4488kB
                Buffers: shared hit=1974, temp read=561 written=562
                ->  Hash Join  (cost=3435.84..5525.84 rows=76463 width=44) (actual time=35.575..97.952 rows=76407.00 loops=1)
                      Hash Cond: ((o.customer_id)::text = (c.customer_id)::text)
                      Buffers: shared hit=1974
                      ->  Hash Join  (cost=1893.84..3783.10 rows=76463 width=44) (actual time=22.200..59.729 rows=76407.00 loops=1)
                            Hash Cond: ((i.order_id)::text = (o.order_id)::text)
                            Buffers: shared hit=1557
                            ->  Seq Scan on olist_order_items i  (cost=0.00..1682.52 rows=78752 width=24) (actual time=0.023..5.075 rows=78752.00 loops=1)
                                  Buf
```

### Consulta 16: frete sobre preco

Sem indice:

```
Sort  (cost=7053.29..7053.30 rows=3 width=171) (actual time=155.040..155.043 rows=10.00 loops=1)
  Sort Key: (round(((100.0 * sum(i.freight_value)) / sum(i.price)), 2)) DESC
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=1974
  ->  HashAggregate  (cost=7052.99..7053.27 rows=3 width=171) (actual time=155.010..155.028 rows=10.00 loops=1)
        Group Key: c.customer_state
        Filter: (sum(i.price) > '0'::numeric)
        Batches: 1  Memory Usage: 40kB
        Buffers: shared hit=1974
        ->  Hash Join  (cost=3435.29..5525.11 rows=76394 width=15) (actual time=34.941..99.676 rows=76407.00 loops=1)
              Hash Cond: ((o.customer_id)::text = (c.customer_id)::text)
              Buffers: shared hit=1974
              ->  Hash Join  (cost=1893.29..3782.55 rows=76394 width=24) (actual time=20.588..59.808 rows=76407.00 loops=1)
                    Hash Cond: ((i.order_id)::text = (o.order_id)::text)
                    Buffers: shared hit=1557
                    ->  Seq Scan on olist_order_items i  (cost=0.00..1682.52 rows=78752 width=24) (actual time=0.025..5.455 rows=78752.00 loops=1)
                          Buffers: shared hit=895
                    ->  Hash  (cost=1287.00..1287.00 rows=48503 width=24) (actual time=20.436..20.437 rows=48526.00 loops=1)
                          Buckets: 65536  Batches: 1  Memory Usage: 3166kB
                          Buffers: shared hit=662
                          ->  Seq Scan on olist_orders o  (cost=0.00..1287.
```

Com indice:

```
Sort  (cost=7055.40..7055.41 rows=3 width=171) (actual time=149.147..149.149 rows=10.00 loops=1)
  Sort Key: (round(((100.0 * sum(i.freight_value)) / sum(i.price)), 2)) DESC
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=1974
  ->  HashAggregate  (cost=7055.10..7055.38 rows=3 width=171) (actual time=149.116..149.138 rows=10.00 loops=1)
        Group Key: c.customer_state
        Filter: (sum(i.price) > '0'::numeric)
        Batches: 1  Memory Usage: 40kB
        Buffers: shared hit=1974
        ->  Hash Join  (cost=3435.84..5525.84 rows=76463 width=15) (actual time=28.677..93.320 rows=76407.00 loops=1)
              Hash Cond: ((o.customer_id)::text = (c.customer_id)::text)
              Buffers: shared hit=1974
              ->  Hash Join  (cost=1893.84..3783.10 rows=76463 width=24) (actual time=15.889..55.321 rows=76407.00 loops=1)
                    Hash Cond: ((i.order_id)::text = (o.order_id)::text)
                    Buffers: shared hit=1557
                    ->  Seq Scan on olist_order_items i  (cost=0.00..1682.52 rows=78752 width=24) (actual time=0.026..5.443 rows=78752.00 loops=1)
                          Buffers: shared hit=895
                    ->  Hash  (cost=1287.00..1287.00 rows=48547 width=24) (actual time=15.825..15.826 rows=48526.00 loops=1)
                          Buckets: 65536  Batches: 1  Memory Usage: 3166kB
                          Buffers: shared hit=662
                          ->  Seq Scan on olist_orders o  (cost=0.00..1287.
```

### Consulta 19: curva abc

Sem indice:

```
Sort  (cost=4829.33..4837.66 rows=3332 width=114) (actual time=85.341..85.466 rows=3333.00 loops=1)
  Sort Key: acumulado.posicao
  Sort Method: quicksort  Memory: 279kB
  Buffers: shared hit=1557
  ->  Subquery Scan on acumulado  (cost=4517.72..4634.37 rows=3332 width=114) (actual time=80.799..84.653 rows=3333.00 loops=1)
        Buffers: shared hit=1557
        ->  WindowAgg  (cost=4517.72..4517.75 rows=3332 width=114) (actual time=80.795..81.630 rows=3333.00 loops=1)
              Window: w2 AS ()
              Storage: Memory  Maximum Storage: 240kB
              Buffers: shared hit=1557
              ->  WindowAgg  (cost=4401.15..4476.10 rows=3332 width=82) (actual time=76.190..79.471 rows=3333.00 loops=1)
                    Window: w1 AS (ORDER BY (sum(i.price)), i.product_id)
                    Storage: Memory  Maximum Storage: 17kB
                    Buffers: shared hit=1557
                    ->  Sort  (cost=4401.13..4409.46 rows=3332 width=42) (actual time=76.179..76.372 rows=3333.00 loops=1)
                          Sort Key: (sum(i.price)) DESC, i.product_id
                          Sort Method: quicksort  Memory: 226kB
                          Buffers: shared hit=1557
                          ->  HashAggregate  (cost=4164.52..4206.17 rows=3332 width=42) (actual time=73.932..74.986 rows=3333.00 loops=1)
                                Group Key: i.product_id
                                Batches: 1  Memory Usage: 1361kB
                                Bu
```

Com indice:

```
Sort  (cost=4830.44..4838.77 rows=3333 width=114) (actual time=82.656..82.842 rows=3333.00 loops=1)
  Sort Key: acumulado.posicao
  Sort Method: quicksort  Memory: 279kB
  Buffers: shared hit=1557
  ->  Subquery Scan on acumulado  (cost=4518.73..4635.42 rows=3333 width=114) (actual time=76.916..81.890 rows=3333.00 loops=1)
        Buffers: shared hit=1557
        ->  WindowAgg  (cost=4518.73..4518.76 rows=3333 width=114) (actual time=76.911..77.953 rows=3333.00 loops=1)
              Window: w2 AS ()
              Storage: Memory  Maximum Storage: 240kB
              Buffers: shared hit=1557
              ->  WindowAgg  (cost=4402.13..4477.10 rows=3333 width=82) (actual time=72.264..75.567 rows=3333.00 loops=1)
                    Window: w1 AS (ORDER BY (sum(i.price)), i.product_id)
                    Storage: Memory  Maximum Storage: 17kB
                    Buffers: shared hit=1557
                    ->  Sort  (cost=4402.11..4410.44 rows=3333 width=42) (actual time=72.256..72.454 rows=3333.00 loops=1)
                          Sort Key: (sum(i.price)) DESC, i.product_id
                          Sort Method: quicksort  Memory: 226kB
                          Buffers: shared hit=1557
                          ->  HashAggregate  (cost=4165.42..4207.08 rows=3333 width=42) (actual time=70.402..71.294 rows=3333.00 loops=1)
                                Group Key: i.product_id
                                Batches: 1  Memory Usage: 1361kB
                                Bu
```

### Consulta 21: concentracao de vendedores

Sem indice:

```
HashAggregate  (cost=4416.11..4421.11 rows=200 width=80) (actual time=74.027..74.030 rows=1.00 loops=1)
  Group Key: count(*) OVER w2
  Batches: 1  Memory Usage: 32kB
  Buffers: shared hit=1557
  ->  WindowAgg  (cost=4349.43..4349.47 rows=1666 width=194) (actual time=73.081..73.451 rows=1666.00 loops=1)
        Window: w2 AS ()
        Storage: Memory  Maximum Storage: 95kB
        Buffers: shared hit=1557
        ->  WindowAgg  (cost=4291.18..4324.48 rows=1666 width=72) (actual time=71.064..72.371 rows=1666.00 loops=1)
              Window: w1 AS (ORDER BY por_vendedor.receita ROWS UNBOUNDED PRECEDING)
              Storage: Memory  Maximum Storage: 17kB
              Buffers: shared hit=1557
              ->  Sort  (cost=4291.16..4295.32 rows=1666 width=32) (actual time=71.050..71.150 rows=1666.00 loops=1)
                    Sort Key: por_vendedor.receita DESC
                    Sort Method: quicksort  Memory: 49kB
                    Buffers: shared hit=1557
                    ->  Subquery Scan on por_vendedor  (cost=4164.52..4202.01 rows=1666 width=32) (actual time=70.063..70.690 rows=1666.00 loops=1)
                          Buffers: shared hit=1557
                          ->  HashAggregate  (cost=4164.52..4185.35 rows=1666 width=42) (actual time=70.062..70.585 rows=1666.00 loops=1)
                                Group Key: i.seller_id
                                Batches: 1  Memory Usage: 689kB
                                Buffers: shared hit=1557
         
```

Com indice:

```
HashAggregate  (cost=4417.00..4422.00 rows=200 width=80) (actual time=74.364..74.367 rows=1.00 loops=1)
  Group Key: count(*) OVER w2
  Batches: 1  Memory Usage: 32kB
  Buffers: shared hit=1557
  ->  WindowAgg  (cost=4350.33..4350.36 rows=1666 width=194) (actual time=73.394..73.767 rows=1666.00 loops=1)
        Window: w2 AS ()
        Storage: Memory  Maximum Storage: 95kB
        Buffers: shared hit=1557
        ->  WindowAgg  (cost=4292.07..4325.37 rows=1666 width=72) (actual time=71.500..72.783 rows=1666.00 loops=1)
              Window: w1 AS (ORDER BY por_vendedor.receita ROWS UNBOUNDED PRECEDING)
              Storage: Memory  Maximum Storage: 17kB
              Buffers: shared hit=1557
              ->  Sort  (cost=4292.05..4296.22 rows=1666 width=32) (actual time=71.492..71.596 rows=1666.00 loops=1)
                    Sort Key: por_vendedor.receita DESC
                    Sort Method: quicksort  Memory: 49kB
                    Buffers: shared hit=1557
                    ->  Subquery Scan on por_vendedor  (cost=4165.42..4202.90 rows=1666 width=32) (actual time=70.690..71.172 rows=1666.00 loops=1)
                          Buffers: shared hit=1557
                          ->  HashAggregate  (cost=4165.42..4186.24 rows=1666 width=42) (actual time=70.689..71.075 rows=1666.00 loops=1)
                                Group Key: i.seller_id
                                Batches: 1  Memory Usage: 689kB
                                Buffers: shared hit=1557
         
```

### Consulta 25: erro do customer id

Sem indice:

```
Nested Loop  (cost=26399.36..26399.48 rows=1 width=104) (actual time=169.503..169.512 rows=1.00 loops=1)
  Buffers: shared hit=3482
  ->  Nested Loop  (cost=18512.33..18512.40 rows=1 width=24) (actual time=100.337..100.343 rows=1.00 loops=1)
        Buffers: shared hit=2403
        ->  Nested Loop  (cost=12278.23..12278.28 rows=1 width=16) (actual time=60.229..60.233 rows=1.00 loops=1)
              Buffers: shared hit=1741
              ->  Aggregate  (cost=5304.45..5304.46 rows=1 width=16) (actual time=16.867..16.868 rows=1.00 loops=1)
                    Buffers: shared hit=662
                    ->  Sort  (cost=5061.94..5183.19 rows=48503 width=12) (actual time=10.104..11.987 rows=48526.00 loops=1)
                          Sort Key: o.customer_id
                          Sort Method: quicksort  Memory: 1537kB
                          Buffers: shared hit=662
                          ->  Seq Scan on olist_orders o  (cost=0.00..1287.00 rows=48503 width=12) (actual time=0.013..6.381 rows=48526.00 loops=1)
                                Filter: ((order_status)::text = 'delivered'::text)
                                Rows Removed by Filter: 1474
                                Buffers: shared hit=662
              ->  Aggregate  (cost=6973.78..6973.79 rows=1 width=16) (actual time=43.359..43.361 rows=1.00 loops=1)
                    Buffers: shared hit=1079
                    ->  Sort  (cost=6731.27..6852.53 rows=48503 width=12) (actual time=36.386..38.331 rows=48526.
```

Com indice:

```
Nested Loop  (cost=22861.24..22861.36 rows=1 width=104) (actual time=173.716..173.723 rows=1.00 loops=1)
  Buffers: shared hit=3898
  ->  Nested Loop  (cost=14969.90..14969.97 rows=1 width=24) (actual time=115.758..115.764 rows=1.00 loops=1)
        Buffers: shared hit=2819
        ->  Nested Loop  (cost=9416.33..9416.38 rows=1 width=16) (actual time=67.617..67.621 rows=1.00 loops=1)
              Buffers: shared hit=1949
              ->  Aggregate  (cost=2438.47..2438.48 rows=1 width=16) (actual time=20.278..20.279 rows=1.00 loops=1)
                    Buffers: shared hit=870
                    ->  Index Scan using ix_orders_customer on olist_orders o  (cost=0.29..2317.10 rows=48547 width=12) (actual time=0.017..13.188 rows=48526.00 loops=1)
                          Filter: ((order_status)::text = 'delivered'::text)
                          Rows Removed by Filter: 1474
                          Index Searches: 1
                          Buffers: shared hit=870
              ->  Aggregate  (cost=6977.86..6977.87 rows=1 width=16) (actual time=47.334..47.336 rows=1.00 loops=1)
                    Buffers: shared hit=1079
                    ->  Sort  (cost=6735.13..6856.49 rows=48547 width=12) (actual time=39.533..41.484 rows=48526.00 loops=1)
                          Sort Key: c.customer_unique_id
                          Sort Method: quicksort  Memory: 1537kB
                          Buffers: shared hit=1079
                          ->  Hash Join  (cost=1542.00..295
```
