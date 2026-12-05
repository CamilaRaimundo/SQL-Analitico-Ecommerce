-- 07. Como as pessoas pagam?
--
-- Nivel: intermediario. Agregacao com varias metricas e filtro no HAVING.
--
-- T-SQL: payment_installments e inteiro, e AVG de inteiro no SQL Server
-- devolve inteiro. Sem a conversao, 1,5 parcela vira 1 sem aviso.

SELECT
    p.payment_type                                                AS forma,
    COUNT(*)                                                      AS transacoes,
    COUNT(DISTINCT p.order_id)                                    AS pedidos,
    ROUND(SUM(p.payment_value), 2)                                AS valor_total,
    ROUND(AVG(p.payment_value), 2)                                AS valor_medio,
    ROUND(AVG(CAST(p.payment_installments AS DECIMAL(18, 4))), 2) AS parcelas_medias,
    MAX(p.payment_installments)                                   AS maior_parcelamento
FROM olist_order_payments p
GROUP BY p.payment_type
HAVING COUNT(*) > 0
ORDER BY valor_total DESC;
