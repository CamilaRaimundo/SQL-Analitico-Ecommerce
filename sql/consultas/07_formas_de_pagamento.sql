-- 07. Como as pessoas pagam?
--
-- Nivel: intermediario. Agregacao com varias metricas e filtro no HAVING.

SELECT
    p.payment_type                              AS forma,
    COUNT(*)                                    AS transacoes,
    COUNT(DISTINCT p.order_id)                  AS pedidos,
    ROUND(SUM(p.payment_value), 2)              AS valor_total,
    ROUND(AVG(p.payment_value), 2)              AS valor_medio,
    ROUND(AVG(p.payment_installments), 2)       AS parcelas_medias,
    MAX(p.payment_installments)                 AS maior_parcelamento
FROM olist_order_payments p
GROUP BY p.payment_type
HAVING COUNT(*) > 0
ORDER BY valor_total DESC;
