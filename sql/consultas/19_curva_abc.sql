-- 19. Curva ABC de produtos.
--
-- Nivel: avancado. Soma acumulada com window function.
--
-- A curva ABC classifica produtos pelo quanto representam do faturamento:
-- A sao os que somam os primeiros 80%, B vai ate 95% e C e o resto. E a base
-- de decisao de estoque: item C nao merece o mesmo espaco que item A.
--
-- O que faz a consulta funcionar e o SUM OVER com ORDER BY, que calcula o
-- acumulado linha a linha na ordem do faturamento. Sem window function isso
-- exigiria subconsulta correlacionada e ficaria lento.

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
        SUM(receita) OVER (ORDER BY receita DESC, product_id)       AS receita_acumulada,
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
