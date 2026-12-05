-- 13. Como se comporta cada safra de clientes?
--
-- Nivel: avancado. Duas CTEs encadeadas e diferenca de meses.
--
-- T-SQL: a conta de meses entre duas datas, que no PostgreSQL usa AGE e
-- EXTRACT de ano e de mes, vira DATEDIFF(MONTH, safra, mes). Atencao ao que
-- DATEDIFF mede: fronteiras de mes cruzadas, e nao meses completos. Aqui as
-- duas datas sao sempre o dia 1, entao os dois jeitos dao o mesmo numero.

WITH primeira_compra AS (
    SELECT
        c.customer_unique_id                                             AS pessoa,
        CAST(MIN(DATETRUNC(month, o.order_purchase_timestamp)) AS DATE)  AS safra
    FROM olist_orders o
    JOIN olist_customers c ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
),
compras AS (
    SELECT
        c.customer_unique_id                                        AS pessoa,
        CAST(DATETRUNC(month, o.order_purchase_timestamp) AS DATE)  AS mes_da_compra,
        SUM(i.price + i.freight_value)                              AS valor
    FROM olist_orders o
    JOIN olist_customers c   ON c.customer_id = o.customer_id
    JOIN olist_order_items i ON i.order_id = o.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id, CAST(DATETRUNC(month, o.order_purchase_timestamp) AS DATE)
)
SELECT
    p.safra,
    DATEDIFF(MONTH, p.safra, c.mes_da_compra)                   AS mes_desde_a_primeira,
    COUNT(DISTINCT c.pessoa)                                    AS pessoas_ativas,
    ROUND(SUM(c.valor), 2)                                      AS receita
FROM compras c
JOIN primeira_compra p ON p.pessoa = c.pessoa
GROUP BY p.safra, DATEDIFF(MONTH, p.safra, c.mes_da_compra)
ORDER BY p.safra, mes_desde_a_primeira;
