-- 16. Quanto o frete pesa sobre o preco, por estado?
--
-- Nivel: intermediario. Razao entre duas somas e cuidado com o denominador.
--
-- T-SQL: igual ao PostgreSQL. O 100.0 na frente garante divisao decimal nos
-- dois bancos.

SELECT
    c.customer_state                                          AS estado,
    COUNT(*)                                                  AS itens,
    ROUND(SUM(i.price), 2)                                    AS total_produto,
    ROUND(SUM(i.freight_value), 2)                            AS total_frete,
    ROUND(100.0 * SUM(i.freight_value) / SUM(i.price), 2)     AS frete_sobre_preco,
    ROUND(AVG(100.0 * i.freight_value / NULLIF(i.price, 0)), 2)
                                                              AS media_das_razoes,
    ROUND(AVG(i.freight_value), 2)                            AS frete_medio
FROM olist_order_items i
JOIN olist_orders o    ON o.order_id = i.order_id
JOIN olist_customers c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered'
GROUP BY c.customer_state
HAVING SUM(i.price) > 0
ORDER BY frete_sobre_preco DESC;
