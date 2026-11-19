-- 09. Quem sao os maiores vendedores?
--
-- Nivel: intermediario. Primeira window function do conjunto.
--
-- RANK e nao ROW_NUMBER: em caso de empate no faturamento, os dois ficam na
-- mesma posicao, que e o comportamento esperado de um ranking comercial. Com
-- ROW_NUMBER o desempate seria arbitrario e o relatorio mudaria de ordem a
-- cada execucao sem nenhum motivo.

SELECT
    i.seller_id                                               AS vendedor,
    s.seller_state                                            AS estado,
    COUNT(DISTINCT i.order_id)                                AS pedidos,
    ROUND(SUM(i.price), 2)                                    AS receita,
    RANK() OVER (ORDER BY SUM(i.price) DESC)                  AS posicao_geral,
    RANK() OVER (PARTITION BY s.seller_state
                 ORDER BY SUM(i.price) DESC)                  AS posicao_no_estado,
    ROUND(100.0 * SUM(i.price) / SUM(SUM(i.price)) OVER (), 4) AS participacao
FROM olist_order_items i
JOIN olist_orders o  ON o.order_id = i.order_id
JOIN olist_sellers s ON s.seller_id = i.seller_id
WHERE o.order_status = 'delivered'
GROUP BY i.seller_id, s.seller_state
ORDER BY receita DESC;
