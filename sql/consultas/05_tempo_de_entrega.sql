-- 05. Quanto tempo leva a entrega?
--
-- Nivel: basico para intermediario. Diferenca entre datas e filtro de nulo.
--
-- O filtro de nulo nao e detalhe burocratico: pedido nao entregue tem data de
-- entrega nula, e a media sobre esses viria errada sem reclamar. Em algumas
-- bases o SQL ate devolve um numero, calculado sobre o subconjunto, e quem le
-- acha que e a media de todos.

SELECT
    COUNT(*)                                                      AS pedidos_entregues,
    ROUND(AVG(EXTRACT(EPOCH FROM (o.order_delivered_customer_date
                                  - o.order_purchase_timestamp)) / 86400.0), 2)
                                                                  AS dias_ate_entrega,
    ROUND(AVG(EXTRACT(EPOCH FROM (o.order_approved_at
                                  - o.order_purchase_timestamp)) / 3600.0), 2)
                                                                  AS horas_ate_aprovar,
    ROUND(AVG(EXTRACT(EPOCH FROM (o.order_estimated_delivery_date
                                  - o.order_delivered_customer_date)) / 86400.0), 2)
                                                                  AS folga_sobre_a_estimativa
FROM olist_orders o
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_approved_at IS NOT NULL;
