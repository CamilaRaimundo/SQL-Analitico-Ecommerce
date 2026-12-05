-- 04. Quais categorias vendem mais?
--
-- Nivel: basico. JOIN com tabela de traducao e LEFT JOIN proposital.
--
-- T-SQL: o SQL Server nao aceita GROUP BY 1 (posicao da coluna). A categoria
-- e calculada uma vez no CROSS APPLY e usada no SELECT e no GROUP BY.

SELECT
    k.categoria,
    COUNT(DISTINCT i.order_id)               AS pedidos,
    COUNT(*)                                 AS itens_vendidos,
    ROUND(SUM(i.price), 2)                   AS receita,
    ROUND(AVG(i.price), 2)                   AS preco_medio
FROM olist_order_items i
JOIN olist_orders o   ON o.order_id = i.order_id
JOIN olist_products p ON p.product_id = i.product_id
LEFT JOIN product_category_translation t
       ON t.product_category_name = p.product_category_name
CROSS APPLY (
    SELECT COALESCE(t.product_category_name_english, p.product_category_name, 'sem categoria')
        AS categoria
) k
WHERE o.order_status = 'delivered'
GROUP BY k.categoria
ORDER BY receita DESC;
