-- 05. Quanto tempo leva a entrega?
--
-- Nivel: basico para intermediario. Diferenca entre datas e filtro de nulo.
--
-- T-SQL: subtrair duas datas nao devolve intervalo. A diferenca em segundos
-- vem de DATEDIFF_BIG(SECOND, inicio, fim), que equivale ao
-- EXTRACT(EPOCH FROM fim - inicio) do PostgreSQL. A versao BIG evita estouro
-- de inteiro em intervalo longo.

SELECT
    COUNT(*)                                                      AS pedidos_entregues,
    ROUND(AVG(DATEDIFF_BIG(SECOND, o.order_purchase_timestamp,
                           o.order_delivered_customer_date) / 86400.0), 2)
                                                                  AS dias_ate_entrega,
    ROUND(AVG(DATEDIFF_BIG(SECOND, o.order_purchase_timestamp,
                           o.order_approved_at) / 3600.0), 2)
                                                                  AS horas_ate_aprovar,
    ROUND(AVG(DATEDIFF_BIG(SECOND, o.order_delivered_customer_date,
                           o.order_estimated_delivery_date) / 86400.0), 2)
                                                                  AS folga_sobre_a_estimativa
FROM olist_orders o
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_approved_at IS NOT NULL;
