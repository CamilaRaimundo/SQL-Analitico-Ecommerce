-- 10. Como a receita evolui mes a mes?
--
-- Nivel: intermediario. LAG para comparar com o periodo anterior.
--
-- T-SQL: DATE_TRUNC('month', x)::DATE vira CAST(DATETRUNC(month, x) AS DATE).
-- DATETRUNC existe a partir do SQL Server 2022. Em versao anterior, o
-- equivalente e DATEFROMPARTS(YEAR(x), MONTH(x), 1).

WITH receita_mensal AS (
    SELECT
        CAST(DATETRUNC(month, o.order_purchase_timestamp) AS DATE) AS mes,
        SUM(i.price + i.freight_value)                             AS receita,
        COUNT(DISTINCT o.order_id)                                 AS pedidos
    FROM olist_orders o
    JOIN olist_order_items i ON i.order_id = o.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY CAST(DATETRUNC(month, o.order_purchase_timestamp) AS DATE)
)
SELECT
    mes,
    ROUND(receita, 2)                                          AS receita,
    pedidos,
    ROUND(LAG(receita) OVER (ORDER BY mes), 2)                 AS receita_mes_anterior,
    ROUND(receita - LAG(receita) OVER (ORDER BY mes), 2)       AS variacao_em_reais,
    ROUND(100.0 * (receita - LAG(receita) OVER (ORDER BY mes))
          / NULLIF(LAG(receita) OVER (ORDER BY mes), 0), 2)    AS variacao_percentual,
    ROUND(AVG(receita) OVER (ORDER BY mes
                             ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2)
                                                               AS media_movel_3_meses
FROM receita_mensal
ORDER BY mes;
