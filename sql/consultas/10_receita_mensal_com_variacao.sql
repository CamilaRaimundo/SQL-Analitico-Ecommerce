-- 10. Como a receita evolui mes a mes?
--
-- Nivel: intermediario. LAG para comparar com o periodo anterior.
--
-- O LAG e o que transforma uma lista de valores em uma analise: sem ele, o
-- leitor precisa fazer a subtracao de cabeca linha a linha.
--
-- O NULLIF no denominador existe para o primeiro mes, que nao tem anterior:
-- sem ele a divisao por zero derrubaria a consulta inteira.

WITH receita_mensal AS (
    SELECT
        DATE_TRUNC('month', o.order_purchase_timestamp)::DATE AS mes,
        SUM(i.price + i.freight_value)                        AS receita,
        COUNT(DISTINCT o.order_id)                            AS pedidos
    FROM olist_orders o
    JOIN olist_order_items i ON i.order_id = o.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY 1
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
