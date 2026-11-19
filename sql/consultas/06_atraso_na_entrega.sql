-- 06. Quantos pedidos atrasam, e quanto?
--
-- Nivel: intermediario. CASE dentro de agregacao.
--
-- Atraso e a diferenca entre a entrega e a data ESTIMADA, nao entre a compra
-- e a entrega. Confundir os dois e o erro classico: uma entrega em 20 dias
-- pode estar adiantada, se a estimativa era 30.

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
                   THEN EXTRACT(EPOCH FROM (o.order_delivered_customer_date
                                            - o.order_estimated_delivery_date)) / 86400.0
              END), 2)                                             AS dias_de_atraso_medio
FROM olist_orders o
JOIN olist_customers c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
GROUP BY c.customer_state
HAVING COUNT(*) >= 10   -- estado com menos de 10 entregas da taxa sem sentido
ORDER BY taxa_de_atraso DESC;
