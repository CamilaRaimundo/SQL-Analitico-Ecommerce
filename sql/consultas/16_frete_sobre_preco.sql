-- 16. Quanto o frete pesa sobre o preco, por estado?
--
-- Nivel: intermediario. Razao entre duas somas e cuidado com o denominador.
--
-- Decisao que muda o resultado: a razao e SUM(frete) / SUM(preco), e nao
-- AVG(frete / preco). Os dois parecem a mesma coisa e nao sao. A media das
-- razoes da peso igual a um item de 10 reais e a um de 1.000, entao um monte
-- de item barato com frete caro distorce o numero.
--
-- Esta diferenca e um caso do paradoxo de Simpson em miniatura, e e material
-- de pergunta de entrevista.

SELECT
    c.customer_state                                          AS estado,
    COUNT(*)                                                  AS itens,
    ROUND(SUM(i.price), 2)                                    AS total_produto,
    ROUND(SUM(i.freight_value), 2)                            AS total_frete,
    ROUND(100.0 * SUM(i.freight_value) / SUM(i.price), 2)     AS frete_sobre_preco,
    -- A media das razoes vai junto so para mostrar a diferenca entre as duas
    -- formas de calcular. Em relatorio de verdade, escolha uma e documente.
    ROUND(AVG(100.0 * i.freight_value / NULLIF(i.price, 0)), 2)
                                                              AS media_das_razoes,
    ROUND(AVG(i.freight_value), 2)                            AS frete_medio
FROM olist_order_items i
JOIN olist_orders o    ON o.order_id = i.order_id
JOIN olist_customers c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered'
GROUP BY c.customer_state
HAVING SUM(i.price) > 0
ORDER BY frete_sobre_preco DESC;
