-- 03. Como os pedidos se distribuem por status?
--
-- Nivel: basico. GROUP BY com percentual sobre o total.
--
-- T-SQL: igual ao PostgreSQL, inclusive a janela sobre a agregacao.
-- O desempate por status continua obrigatorio pelo mesmo motivo.

SELECT
    order_status                                            AS status,
    COUNT(*)                                                AS pedidos,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)      AS percentual
FROM olist_orders
GROUP BY order_status
ORDER BY pedidos DESC, status;
