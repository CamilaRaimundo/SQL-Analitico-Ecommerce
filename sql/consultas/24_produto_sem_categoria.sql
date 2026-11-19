-- 24. Qual o tamanho do buraco de cadastro de categoria?
--
-- Nivel: basico para intermediario, com valor de qualidade de dado.
--
-- Produto sem categoria some de qualquer relatorio agrupado por categoria.
-- Medir o tamanho do buraco antes de publicar o relatorio evita a situacao
-- em que alguem pergunta por que a soma das categorias nao bate com o total.

SELECT
    CASE WHEN p.product_category_name IS NULL
         THEN 'sem categoria' ELSE 'com categoria' END      AS situacao,
    COUNT(DISTINCT p.product_id)                            AS produtos,
    COUNT(i.order_id)                                       AS itens_vendidos,
    ROUND(COALESCE(SUM(i.price), 0), 2)                     AS receita,
    ROUND(100.0 * COALESCE(SUM(i.price), 0)
          / SUM(SUM(COALESCE(i.price, 0))) OVER (), 2)      AS percentual_da_receita
FROM olist_products p
LEFT JOIN olist_order_items i ON i.product_id = p.product_id
GROUP BY 1
ORDER BY 1;
