-- 19. Curva ABC de produtos.
--
-- Nivel: avancado. Soma acumulada com window function.
--
-- T-SQL: o quadro da janela fica explicito (ROWS UNBOUNDED PRECEDING). Sem
-- ele o SQL Server usa RANGE, que soma junto as linhas empatadas e e mais
-- lento. Aqui a ordem desempata por product_id, entao o resultado e o mesmo.

WITH receita_por_produto AS (
    SELECT
        i.product_id,
        SUM(i.price) AS receita
    FROM olist_order_items i
    JOIN olist_orders o ON o.order_id = i.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY i.product_id
),
acumulado AS (
    SELECT
        product_id,
        receita,
        SUM(receita) OVER (ORDER BY receita DESC, product_id
                           ROWS UNBOUNDED PRECEDING)                AS receita_acumulada,
        SUM(receita) OVER ()                                        AS receita_total,
        ROW_NUMBER() OVER (ORDER BY receita DESC, product_id)       AS posicao
    FROM receita_por_produto
)
SELECT
    product_id                                              AS produto,
    posicao,
    ROUND(receita, 2)                                       AS receita,
    ROUND(100.0 * receita_acumulada / receita_total, 2)     AS percentual_acumulado,
    CASE
        WHEN 100.0 * receita_acumulada / receita_total <= 80  THEN 'A'
        WHEN 100.0 * receita_acumulada / receita_total <= 95  THEN 'B'
        ELSE 'C'
    END                                                     AS classe
FROM acumulado
ORDER BY posicao;
