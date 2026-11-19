-- 08. Quem parcela mais compra mais?
--
-- Nivel: intermediario. CASE para criar faixa e agregacao por ela.
--
-- Pergunta de negocio real: se o ticket cresce com o parcelamento, oferecer
-- mais parcelas pode aumentar a venda. Atencao na leitura: isto e correlacao.
-- Pode ser que quem ja ia comprar caro e que escolhe parcelar. Provar causa
-- exigiria teste, nao consulta.

SELECT
    CASE
        WHEN p.payment_installments = 1  THEN '1 - a vista'
        WHEN p.payment_installments <= 3 THEN '2 - ate 3x'
        WHEN p.payment_installments <= 6 THEN '3 - ate 6x'
        WHEN p.payment_installments <= 12 THEN '4 - ate 12x'
        ELSE '5 - acima de 12x'
    END                                        AS faixa_de_parcelamento,
    COUNT(*)                                   AS transacoes,
    ROUND(AVG(p.payment_value), 2)             AS ticket_medio,
    ROUND(SUM(p.payment_value), 2)             AS valor_total
FROM olist_order_payments p
WHERE p.payment_type = 'credit_card'
GROUP BY 1
ORDER BY 1;
