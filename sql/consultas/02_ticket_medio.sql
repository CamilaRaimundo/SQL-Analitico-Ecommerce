-- 02. Qual o ticket medio por pedido?
--
-- Nivel: basico, com uma armadilha.
--
-- A armadilha: dividir SUM(price) por COUNT(*) da o valor medio do ITEM, nao
-- do pedido, porque a tabela de itens tem uma linha por produto. O ticket do
-- pedido exige agregar por pedido primeiro, e por isso a subconsulta.
--
-- A diferenca nao e pequena: um pedido medio desta base tem mais de um item,
-- entao o calculo errado subestima o ticket.

WITH valor_por_pedido AS (
    SELECT
        o.order_id,
        SUM(i.price + i.freight_value) AS valor_do_pedido,
        COUNT(*)                       AS itens
    FROM olist_orders o
    JOIN olist_order_items i ON i.order_id = o.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY o.order_id
)
SELECT
    COUNT(*)                            AS pedidos,
    ROUND(AVG(valor_do_pedido), 2)      AS ticket_medio,
    ROUND(AVG(itens), 2)                AS itens_por_pedido,
    -- A mediana entra junto de proposito: quando ela fica bem abaixo da
    -- media, ha poucos pedidos grandes puxando o numero, e reportar so a
    -- media daria a impressao errada do pedido tipico.
    ROUND(CAST(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY valor_do_pedido) AS NUMERIC), 2)
        AS mediana_do_pedido
FROM valor_por_pedido;
