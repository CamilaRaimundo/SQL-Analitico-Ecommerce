-- 18. O erro de JOIN que infla a receita, medido.
--
-- Nivel: avancado. Esta consulta existe para ensinar, nao para reportar.
--
-- T-SQL: igual ao PostgreSQL. O fan-out nao depende de banco, e o tamanho do
-- erro tem que sair o mesmo nos dois.

WITH
errado AS (
    SELECT SUM(i.price + i.freight_value) AS receita
    FROM olist_orders o
    JOIN olist_order_items i    ON i.order_id = o.order_id
    JOIN olist_order_payments p ON p.order_id = o.order_id
    WHERE o.order_status = 'delivered'
),
itens_por_pedido AS (
    SELECT order_id, SUM(price + freight_value) AS valor
    FROM olist_order_items
    GROUP BY order_id
),
certo AS (
    SELECT SUM(ip.valor) AS receita
    FROM olist_orders o
    JOIN itens_por_pedido ip ON ip.order_id = o.order_id
    WHERE o.order_status = 'delivered'
),
pago AS (
    SELECT SUM(p.payment_value) AS receita
    FROM olist_orders o
    JOIN olist_order_payments p ON p.order_id = o.order_id
    WHERE o.order_status = 'delivered'
)
SELECT
    ROUND(c.receita, 2)                                       AS receita_correta,
    ROUND(e.receita, 2)                                       AS receita_inflada,
    ROUND(pg.receita, 2)                                      AS valor_pago,
    ROUND(e.receita - c.receita, 2)                           AS diferenca,
    ROUND(100.0 * (e.receita - c.receita) / c.receita, 2)     AS percentual_de_inflacao
FROM certo c CROSS JOIN errado e CROSS JOIN pago pg;
