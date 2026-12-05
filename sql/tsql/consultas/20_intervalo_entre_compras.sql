-- 20. Quanto tempo passa entre uma compra e a proxima?
--
-- Nivel: avancado. LAG particionado por cliente.
--
-- T-SQL: o intervalo vem de DATEDIFF_BIG, e a mediana, de PERCENTILE_CONT
-- como funcao de janela numa CTE, porque no SQL Server ele nao agrega
-- sozinho (ver consulta 02).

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
),
intervalos AS (
    SELECT DATEDIFF_BIG(SECOND, momento_anterior, momento) / 86400.0 AS dias
    FROM com_anterior
    WHERE momento_anterior IS NOT NULL
),
com_mediana AS (
    SELECT
        dias,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY dias) OVER () AS mediana
    FROM intervalos
)
SELECT
    COUNT(*)                                        AS intervalos_observados,
    ROUND(AVG(dias), 2)                             AS dias_medios,
    ROUND(CAST(MAX(mediana) AS NUMERIC(18, 4)), 2)  AS dias_medianos,
    ROUND(MIN(dias), 2)                             AS menor_intervalo,
    ROUND(MAX(dias), 2)                             AS maior_intervalo
FROM com_mediana;
