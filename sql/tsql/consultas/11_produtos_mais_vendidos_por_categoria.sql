-- 11. Qual o produto mais vendido de cada categoria?
--
-- Nivel: intermediario para avancado. ROW_NUMBER com PARTITION para pegar o
-- primeiro de cada grupo.
--
-- T-SQL: igual ao PostgreSQL. As colunas vao nomeadas em vez de SELECT *,
-- que e o que se espera de codigo que vai para producao nos dois bancos.

WITH venda_por_produto AS (
    SELECT
        p.product_category_name       AS categoria,
        i.product_id,
        COUNT(*)                      AS itens_vendidos,
        SUM(i.price)                  AS receita
    FROM olist_order_items i
    JOIN olist_orders o   ON o.order_id = i.order_id
    JOIN olist_products p ON p.product_id = i.product_id
    WHERE o.order_status = 'delivered'
      AND p.product_category_name IS NOT NULL
    GROUP BY p.product_category_name, i.product_id
),
ordenado AS (
    SELECT
        categoria,
        product_id,
        itens_vendidos,
        receita,
        ROW_NUMBER() OVER (PARTITION BY categoria ORDER BY receita DESC, product_id)
            AS posicao
    FROM venda_por_produto
)
SELECT categoria, product_id AS produto, itens_vendidos, ROUND(receita, 2) AS receita
FROM ordenado
WHERE posicao = 1
ORDER BY receita DESC;
