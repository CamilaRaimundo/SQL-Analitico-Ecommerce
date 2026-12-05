-- 15. Atraso derruba a nota da avaliacao?
--
-- Nivel: avancado. JOIN com avaliacao, faixa por CASE e leitura cuidadosa.
--
-- T-SQL, duas diferencas: review_score e inteiro, entao AVG precisa de
-- conversao para nao truncar a nota media. E a faixa vem de CROSS APPLY,
-- porque o SQL Server nao aceita GROUP BY 1.

WITH entrega AS (
    SELECT
        o.order_id,
        DATEDIFF_BIG(SECOND, o.order_estimated_delivery_date,
                     o.order_delivered_customer_date) / 86400.0 AS dias_de_atraso
    FROM olist_orders o
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
      AND o.order_estimated_delivery_date IS NOT NULL
)
SELECT
    f.faixa,
    COUNT(*)                                                AS pedidos,
    ROUND(AVG(CAST(r.review_score AS DECIMAL(18, 4))), 3)   AS nota_media,
    ROUND(100.0 * SUM(CASE WHEN r.review_score <= 2 THEN 1 ELSE 0 END)
          / COUNT(*), 2)                                    AS percentual_de_nota_baixa
FROM entrega e
JOIN olist_order_reviews r ON r.order_id = e.order_id
CROSS APPLY (
    SELECT CASE
        WHEN e.dias_de_atraso <= -10 THEN '1 - adiantou mais de 10 dias'
        WHEN e.dias_de_atraso <= 0   THEN '2 - dentro do prazo'
        WHEN e.dias_de_atraso <= 7   THEN '3 - atrasou ate 1 semana'
        WHEN e.dias_de_atraso <= 30  THEN '4 - atrasou ate 1 mes'
        ELSE '5 - atrasou mais de 1 mes'
    END AS faixa
) f
GROUP BY f.faixa
ORDER BY f.faixa;
