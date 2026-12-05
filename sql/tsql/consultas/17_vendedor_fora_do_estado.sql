-- 17. Comprar de vendedor de outro estado atrasa mais?
--
-- Nivel: avancado. Autocomparacao entre duas dimensoes e CASE booleano.
--
-- T-SQL: diferenca de datas por DATEDIFF_BIG e a origem calculada em
-- CROSS APPLY, no lugar do GROUP BY 1.

WITH entrega_por_pedido_e_vendedor AS (
    SELECT DISTINCT
        o.order_id,
        i.seller_id,
        c.customer_state AS estado_do_cliente,
        s.seller_state   AS estado_do_vendedor,
        DATEDIFF_BIG(SECOND, o.order_purchase_timestamp,
                     o.order_delivered_customer_date) / 86400.0  AS dias_ate_entregar,
        CASE WHEN o.order_delivered_customer_date > o.order_estimated_delivery_date
             THEN 1 ELSE 0 END                                   AS atrasou
    FROM olist_orders o
    JOIN olist_customers c   ON c.customer_id = o.customer_id
    JOIN olist_order_items i ON i.order_id = o.order_id
    JOIN olist_sellers s     ON s.seller_id = i.seller_id
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
)
SELECT
    g.origem,
    COUNT(*)                                              AS pedidos,
    ROUND(AVG(e.dias_ate_entregar), 2)                    AS dias_medios,
    ROUND(100.0 * SUM(e.atrasou) / COUNT(*), 2)           AS taxa_de_atraso
FROM entrega_por_pedido_e_vendedor e
CROSS APPLY (
    SELECT CASE WHEN e.estado_do_cliente = e.estado_do_vendedor
                THEN 'mesmo estado' ELSE 'estado diferente' END AS origem
) g
GROUP BY g.origem
ORDER BY g.origem;
