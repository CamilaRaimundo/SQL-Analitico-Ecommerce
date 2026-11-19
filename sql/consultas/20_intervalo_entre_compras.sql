-- 20. Quanto tempo passa entre uma compra e a proxima?
--
-- Nivel: avancado. LAG particionado por cliente.
--
-- Este numero define a janela de reativacao: se o intervalo tipico e de 90
-- dias, cobrar quem esta a 100 dias sem comprar faz sentido; cobrar quem
-- esta a 20 e incomodar.
--
-- Repare no PARTITION BY: sem ele, o LAG compararia o pedido de um cliente
-- com o do cliente anterior na ordenacao, o que daria um numero sem
-- significado nenhum e sem erro nenhum.

WITH compras AS (
    SELECT DISTINCT
        c.customer_unique_id        AS pessoa,
        o.order_id,
        o.order_purchase_timestamp  AS momento
    FROM olist_orders o
    JOIN olist_customers c ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
),
com_anterior AS (
    SELECT
        pessoa,
        momento,
        LAG(momento) OVER (PARTITION BY pessoa ORDER BY momento) AS momento_anterior
    FROM compras
)
SELECT
    COUNT(*)                                                             AS intervalos_observados,
    ROUND(AVG(EXTRACT(EPOCH FROM (momento - momento_anterior)) / 86400.0), 2)
                                                                         AS dias_medios,
    ROUND(CAST(PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (momento - momento_anterior)) / 86400.0) AS NUMERIC), 2)
                                                                         AS dias_medianos,
    ROUND(MIN(EXTRACT(EPOCH FROM (momento - momento_anterior)) / 86400.0), 2)
                                                                         AS menor_intervalo,
    ROUND(MAX(EXTRACT(EPOCH FROM (momento - momento_anterior)) / 86400.0), 2)
                                                                         AS maior_intervalo
FROM com_anterior
WHERE momento_anterior IS NOT NULL;
