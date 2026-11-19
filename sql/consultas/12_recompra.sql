-- 12. Quantos clientes compram mais de uma vez?
--
-- Nivel: avancado pela armadilha, nao pela sintaxe.
--
-- A armadilha e a razao de ser desta consulta: nesta base, customer_id MUDA a
-- cada pedido. Quem identifica a pessoa e customer_unique_id. Agrupar por
-- customer_id daria taxa de recompra zero, e o numero pareceria legitimo.
--
-- E um caso concreto do erro que nao levanta excecao: devolve menos do que
-- devia, o resultado continua plausivel, e ninguem percebe. A consulta 25
-- mede o tamanho dessa diferenca de proposito.

WITH pedidos_por_pessoa AS (
    SELECT
        c.customer_unique_id              AS pessoa,
        COUNT(DISTINCT o.order_id)        AS pedidos,
        SUM(i.price + i.freight_value)    AS valor_total
    FROM olist_orders o
    JOIN olist_customers c   ON c.customer_id = o.customer_id
    JOIN olist_order_items i ON i.order_id = o.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
)
SELECT
    COUNT(*)                                                     AS pessoas,
    SUM(CASE WHEN pedidos > 1 THEN 1 ELSE 0 END)                 AS compraram_mais_de_uma_vez,
    ROUND(100.0 * SUM(CASE WHEN pedidos > 1 THEN 1 ELSE 0 END)
          / COUNT(*), 2)                                         AS taxa_de_recompra,
    ROUND(AVG(pedidos), 3)                                       AS pedidos_por_pessoa,
    ROUND(AVG(valor_total), 2)                                   AS valor_por_pessoa,
    -- Quanto da receita viria de quem repete. Numa operacao com recompra
    -- baixa, este numero mostra o tamanho da oportunidade de retencao.
    ROUND(100.0 * SUM(CASE WHEN pedidos > 1 THEN valor_total ELSE 0 END)
          / SUM(valor_total), 2)                                 AS receita_de_recorrentes
FROM pedidos_por_pessoa;
