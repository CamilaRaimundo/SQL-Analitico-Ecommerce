-- 04. Quais categorias vendem mais?
--
-- Nivel: basico. JOIN com tabela de traducao e LEFT JOIN proposital.
--
-- LEFT JOIN na traducao, e nao INNER: ha categoria sem traducao cadastrada,
-- e com INNER ela sumiria do relatorio em silencio. O COALESCE deixa visivel
-- que falta traducao em vez de esconder a linha.

SELECT
    COALESCE(t.product_category_name_english, p.product_category_name, 'sem categoria')
                                             AS categoria,
    COUNT(DISTINCT i.order_id)               AS pedidos,
    COUNT(*)                                 AS itens_vendidos,
    ROUND(SUM(i.price), 2)                   AS receita,
    ROUND(AVG(i.price), 2)                   AS preco_medio
FROM olist_order_items i
JOIN olist_orders o   ON o.order_id = i.order_id
JOIN olist_products p ON p.product_id = i.product_id
LEFT JOIN product_category_translation t
       ON t.product_category_name = p.product_category_name
WHERE o.order_status = 'delivered'
GROUP BY 1
ORDER BY receita DESC;
