-- 24. Qual o tamanho do buraco de cadastro de categoria?
--
-- Nivel: basico para intermediario, com valor de qualidade de dado.
--
-- T-SQL: a situacao vem de CROSS APPLY, no lugar do GROUP BY 1.

SELECT
    s.situacao,
    COUNT(DISTINCT p.product_id)                            AS produtos,
    COUNT(i.order_id)                                       AS itens_vendidos,
    ROUND(COALESCE(SUM(i.price), 0), 2)                     AS receita,
    ROUND(100.0 * COALESCE(SUM(i.price), 0)
          / SUM(SUM(COALESCE(i.price, 0))) OVER (), 2)      AS percentual_da_receita
FROM olist_products p
LEFT JOIN olist_order_items i ON i.product_id = p.product_id
CROSS APPLY (
    SELECT CASE WHEN p.product_category_name IS NULL
                THEN 'sem categoria' ELSE 'com categoria' END AS situacao
) s
GROUP BY s.situacao
ORDER BY s.situacao;
