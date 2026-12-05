-- 12. Quantos clientes compram mais de uma vez?
--
-- Nivel: avancado pela armadilha, nao pela sintaxe.
--
-- T-SQL: AVG(pedidos) seria media inteira no SQL Server, e 1,2 pedido por
-- pessoa viraria 1. A conversao para decimal mantem o numero certo.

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
    ROUND(AVG(CAST(pedidos AS DECIMAL(18, 4))), 3)               AS pedidos_por_pessoa,
    ROUND(AVG(valor_total), 2)                                   AS valor_por_pessoa,
    ROUND(100.0 * SUM(CASE WHEN pedidos > 1 THEN valor_total ELSE 0 END)
          / SUM(valor_total), 2)                                 AS receita_de_recorrentes
FROM pedidos_por_pessoa;
