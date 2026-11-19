-- 03. Como os pedidos se distribuem por status?
--
-- Nivel: basico. GROUP BY com percentual sobre o total.
--
-- Primeira consulta a rodar numa base nova: antes de calcular qualquer
-- receita, e preciso saber quanto da base e pedido que de fato aconteceu.

SELECT
    order_status                                            AS status,
    COUNT(*)                                                AS pedidos,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)      AS percentual
FROM olist_orders
GROUP BY order_status
-- O desempate por nome nao e enfeite. Sem ele, dois status com a mesma
-- contagem saem em ordem diferente a cada execucao, e cada banco escolhe uma.
-- O teste de integracao deste projeto pegou exatamente isso: PostgreSQL e
-- DuckDB devolviam "canceled" e "processing" trocados de lugar.
--
-- Em relatorio isso aparece como tabela que muda de ordem sem motivo entre
-- um dia e outro, e alguem acaba reportando como defeito de dado.
ORDER BY pedidos DESC, status;
