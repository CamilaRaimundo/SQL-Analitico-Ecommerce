-- 02. Qual o ticket medio por pedido?
--
-- Nivel: basico, com uma armadilha.
--
-- T-SQL, duas diferencas:
--   1. PERCENTILE_CONT no SQL Server so existe como funcao de janela (com
--      OVER). Ele nao agrega sozinho como no PostgreSQL, entao a mediana e
--      calculada numa CTE e lida com MAX, que devolve o unico valor dela.
--   2. AVG sobre coluna inteira devolve inteiro no SQL Server. AVG de 1, 1 e
--      2 da 1, e nao 1,33. Por isso a contagem de itens vira decimal antes.

WITH valor_por_pedido AS (
    SELECT
        o.order_id,
        SUM(i.price + i.freight_value) AS valor_do_pedido,
        COUNT(*)                       AS itens
    FROM olist_orders o
    JOIN olist_order_items i ON i.order_id = o.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY o.order_id
),
com_mediana AS (
    SELECT
        valor_do_pedido,
        itens,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY valor_do_pedido) OVER () AS mediana
    FROM valor_por_pedido
)
SELECT
    COUNT(*)                                            AS pedidos,
    ROUND(AVG(valor_do_pedido), 2)                      AS ticket_medio,
    ROUND(AVG(CAST(itens AS DECIMAL(18, 4))), 2)        AS itens_por_pedido,
    ROUND(CAST(MAX(mediana) AS NUMERIC(18, 4)), 2)      AS mediana_do_pedido
FROM com_mediana;
