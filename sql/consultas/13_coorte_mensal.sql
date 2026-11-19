-- 13. Como se comporta cada safra de clientes?
--
-- Nivel: avancado. Duas CTEs encadeadas e diferenca de meses.
--
-- Coorte agrupa clientes pelo mes da PRIMEIRA compra e acompanha o que cada
-- grupo faz nos meses seguintes. E a analise que separa crescimento real de
-- crescimento que so vem de aquisicao nova: uma empresa pode faturar mais
-- todo mes e, ao mesmo tempo, perder todos os clientes antigos.
--
-- A coluna mes_desde_a_primeira e o eixo que permite comparar safras de
-- tamanhos diferentes lado a lado. Sem ela, cada safra comecaria num mes
-- diferente do calendario e o grafico nao se sobreporia.

WITH primeira_compra AS (
    SELECT
        c.customer_unique_id                                       AS pessoa,
        MIN(DATE_TRUNC('month', o.order_purchase_timestamp))::DATE AS safra
    FROM olist_orders o
    JOIN olist_customers c ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
),
compras AS (
    SELECT
        c.customer_unique_id                                  AS pessoa,
        DATE_TRUNC('month', o.order_purchase_timestamp)::DATE AS mes_da_compra,
        SUM(i.price + i.freight_value)                        AS valor
    FROM olist_orders o
    JOIN olist_customers c   ON c.customer_id = o.customer_id
    JOIN olist_order_items i ON i.order_id = o.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY 1, 2
)
SELECT
    p.safra,
    (EXTRACT(YEAR FROM AGE(c.mes_da_compra, p.safra)) * 12
     + EXTRACT(MONTH FROM AGE(c.mes_da_compra, p.safra)))::INT  AS mes_desde_a_primeira,
    COUNT(DISTINCT c.pessoa)                                    AS pessoas_ativas,
    ROUND(SUM(c.valor), 2)                                      AS receita
FROM compras c
JOIN primeira_compra p ON p.pessoa = c.pessoa
GROUP BY p.safra, 2
ORDER BY p.safra, mes_desde_a_primeira;
