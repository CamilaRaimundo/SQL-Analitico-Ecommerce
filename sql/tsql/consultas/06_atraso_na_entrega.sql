-- 06. Quantos pedidos atrasam, e quanto?
--
-- Nivel: intermediario. CASE dentro de agregacao.
--
-- T-SQL: a diferenca de datas sai de DATEDIFF_BIG, como na consulta 05.

SELECT
    c.customer_state                                               AS estado,
    COUNT(*)                                                       AS entregues,
    SUM(CASE WHEN o.order_delivered_customer_date
                  > o.order_estimated_delivery_date THEN 1 ELSE 0 END)
                                                                   AS atrasados,
    ROUND(100.0 * SUM(CASE WHEN o.order_delivered_customer_date
                                > o.order_estimated_delivery_date
                           THEN 1 ELSE 0 END) / COUNT(*), 2)       AS taxa_de_atraso,
    ROUND(AVG(CASE WHEN o.order_delivered_customer_date
                        > o.order_estimated_delivery_date
                   THEN DATEDIFF_BIG(SECOND, o.order_estimated_delivery_date,
                                     o.order_delivered_customer_date) / 86400.0
              END), 2)                                             AS dias_de_atraso_medio
FROM olist_orders o
JOIN olist_customers c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
GROUP BY c.customer_state
HAVING COUNT(*) >= 10
ORDER BY taxa_de_atraso DESC;
