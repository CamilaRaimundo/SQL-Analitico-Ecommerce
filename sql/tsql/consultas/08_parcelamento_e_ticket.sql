-- 08. Quem parcela mais compra mais?
--
-- Nivel: intermediario. CASE para criar faixa e agregacao por ela.
--
-- T-SQL: sem GROUP BY 1. A faixa e calculada uma vez no CROSS APPLY e usada
-- no SELECT, no GROUP BY e no ORDER BY, em vez de repetir o CASE tres vezes.

SELECT
    f.faixa_de_parcelamento,
    COUNT(*)                                   AS transacoes,
    ROUND(AVG(p.payment_value), 2)             AS ticket_medio,
    ROUND(SUM(p.payment_value), 2)             AS valor_total
FROM olist_order_payments p
CROSS APPLY (
    SELECT CASE
        WHEN p.payment_installments = 1  THEN '1 - a vista'
        WHEN p.payment_installments <= 3 THEN '2 - ate 3x'
        WHEN p.payment_installments <= 6 THEN '3 - ate 6x'
        WHEN p.payment_installments <= 12 THEN '4 - ate 12x'
        ELSE '5 - acima de 12x'
    END AS faixa_de_parcelamento
) f
WHERE p.payment_type = 'credit_card'
GROUP BY f.faixa_de_parcelamento
ORDER BY f.faixa_de_parcelamento;
