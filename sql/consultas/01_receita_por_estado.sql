-- 01. Quanto cada estado fatura?
--
-- Nivel: basico. JOIN, GROUP BY, ORDER BY.
--
-- Decisao: receita aqui e preco do item mais frete, porque e o que o cliente
-- pagou. Somar so price subestima o faturamento em cerca de 20% nesta base,
-- que e quanto o frete pesa num marketplace de produto fisico.
--
-- So pedidos entregues. Pedido cancelado nao e receita, e incluir todos os
-- status infla o numero sem ninguem notar.

SELECT
    c.customer_state                           AS estado,
    COUNT(DISTINCT o.order_id)                 AS pedidos,
    ROUND(SUM(i.price), 2)                     AS receita_produto,
    ROUND(SUM(i.freight_value), 2)             AS receita_frete,
    ROUND(SUM(i.price + i.freight_value), 2)   AS receita_total
FROM olist_orders o
JOIN olist_customers c  ON c.customer_id = o.customer_id
JOIN olist_order_items i ON i.order_id = o.order_id
WHERE o.order_status = 'delivered'
GROUP BY c.customer_state
ORDER BY receita_total DESC;
