-- 21. Qual a concentracao do faturamento entre vendedores?
--
-- Nivel: avancado. Percentil e acumulado para medir concentracao.
--
-- T-SQL: GREATEST so chegou ao SQL Server na versao 2022. Em versao
-- anterior, o mesmo efeito sai de um CASE. A divisao total_vendedores / 10
-- e inteira nos dois bancos, e e isso que se quer aqui.

WITH por_vendedor AS (
    SELECT
        i.seller_id,
        SUM(i.price) AS receita
    FROM olist_order_items i
    JOIN olist_orders o ON o.order_id = i.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY i.seller_id
),
ordenado AS (
    SELECT
        seller_id,
        receita,
        ROW_NUMBER() OVER (ORDER BY receita DESC)                  AS posicao,
        COUNT(*) OVER ()                                           AS total_vendedores,
        SUM(receita) OVER (ORDER BY receita DESC
                           ROWS UNBOUNDED PRECEDING)               AS acumulado,
        SUM(receita) OVER ()                                       AS total_receita
    FROM por_vendedor
)
SELECT
    total_vendedores,
    SUM(CASE WHEN posicao <= GREATEST(total_vendedores / 10, 1) THEN 1 ELSE 0 END)
                                                                   AS vendedores_do_top_10_pct,
    ROUND(100.0 * MAX(CASE WHEN posicao = GREATEST(total_vendedores / 10, 1)
                           THEN acumulado END) / MAX(total_receita), 2)
                                                                   AS receita_do_top_10_pct,
    ROUND(100.0 * MAX(CASE WHEN posicao = 1 THEN acumulado END)
          / MAX(total_receita), 2)                                 AS receita_do_maior
FROM ordenado
GROUP BY total_vendedores;
