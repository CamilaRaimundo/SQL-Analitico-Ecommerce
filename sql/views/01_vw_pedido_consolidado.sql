-- View que resolve o fan-out de uma vez por todas.
--
-- A consulta 18 mostra que juntar item e pagamento no mesmo JOIN infla a
-- receita. Esta view agrega cada tabela antes e entrega uma linha por pedido,
-- de forma que quem consumir nao consiga cometer o erro.
--
-- E a ideia central de camada semantica: em vez de escrever no manual "nao
-- junte essas duas tabelas", a gente entrega um objeto em que o erro nao
-- esta disponivel.

CREATE OR REPLACE VIEW vw_pedido_consolidado AS
WITH itens AS (
    SELECT
        order_id,
        COUNT(*)                        AS quantidade_de_itens,
        COUNT(DISTINCT seller_id)       AS vendedores_distintos,
        SUM(price)                      AS valor_produto,
        SUM(freight_value)              AS valor_frete,
        SUM(price + freight_value)      AS valor_total
    FROM olist_order_items
    GROUP BY order_id
),
pagamentos AS (
    SELECT
        order_id,
        COUNT(*)                        AS formas_de_pagamento,
        MAX(payment_installments)       AS maior_parcelamento,
        SUM(payment_value)              AS valor_pago
    FROM olist_order_payments
    GROUP BY order_id
),
avaliacao AS (
    -- Um pedido pode ter mais de uma avaliacao no dataset original. AVG
    -- resolve sem multiplicar linha.
    SELECT order_id, AVG(review_score) AS nota_media, COUNT(*) AS avaliacoes
    FROM olist_order_reviews
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.order_status                              AS status,
    c.customer_unique_id                        AS pessoa,
    c.customer_state                            AS estado_do_cliente,
    o.order_purchase_timestamp                  AS comprado_em,
    o.order_delivered_customer_date             AS entregue_em,
    o.order_estimated_delivery_date             AS previsto_para,
    COALESCE(i.quantidade_de_itens, 0)          AS itens,
    COALESCE(i.vendedores_distintos, 0)         AS vendedores,
    COALESCE(i.valor_produto, 0)                AS valor_produto,
    COALESCE(i.valor_frete, 0)                  AS valor_frete,
    COALESCE(i.valor_total, 0)                  AS valor_total,
    COALESCE(pg.formas_de_pagamento, 0)         AS formas_de_pagamento,
    pg.maior_parcelamento,
    COALESCE(pg.valor_pago, 0)                  AS valor_pago,
    a.nota_media,
    CASE
        WHEN o.order_delivered_customer_date IS NULL THEN NULL
        WHEN o.order_delivered_customer_date > o.order_estimated_delivery_date THEN TRUE
        ELSE FALSE
    END                                         AS atrasou
FROM olist_orders o
JOIN olist_customers c  ON c.customer_id = o.customer_id
LEFT JOIN itens i       ON i.order_id = o.order_id
LEFT JOIN pagamentos pg ON pg.order_id = o.order_id
LEFT JOIN avaliacao a   ON a.order_id = o.order_id;
