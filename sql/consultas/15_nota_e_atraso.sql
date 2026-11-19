-- 15. Atraso derruba a nota da avaliacao?
--
-- Nivel: avancado. JOIN com avaliacao, faixa por CASE e leitura cuidadosa.
--
-- Pergunta com valor de negocio direto: se a nota cai com o atraso, investir
-- em logistica melhora a reputacao, que afeta a conversao.
--
-- Cuidado na leitura, e isto vale como resposta de entrevista: a consulta
-- mostra associacao, nao causa. Pode haver um terceiro fator, como categoria
-- de produto pesado, que atrasa mais e decepciona mais por outro motivo.
-- Provar causa exigiria experimento, nao consulta.

WITH entrega AS (
    SELECT
        o.order_id,
        EXTRACT(EPOCH FROM (o.order_delivered_customer_date
                            - o.order_estimated_delivery_date)) / 86400.0 AS dias_de_atraso
    FROM olist_orders o
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
      AND o.order_estimated_delivery_date IS NOT NULL
)
SELECT
    CASE
        WHEN e.dias_de_atraso <= -10 THEN '1 - adiantou mais de 10 dias'
        WHEN e.dias_de_atraso <= 0   THEN '2 - dentro do prazo'
        WHEN e.dias_de_atraso <= 7   THEN '3 - atrasou ate 1 semana'
        WHEN e.dias_de_atraso <= 30  THEN '4 - atrasou ate 1 mes'
        ELSE '5 - atrasou mais de 1 mes'
    END                                     AS faixa,
    COUNT(*)                                AS pedidos,
    ROUND(AVG(r.review_score), 3)           AS nota_media,
    ROUND(100.0 * SUM(CASE WHEN r.review_score <= 2 THEN 1 ELSE 0 END)
          / COUNT(*), 2)                    AS percentual_de_nota_baixa
FROM entrega e
JOIN olist_order_reviews r ON r.order_id = e.order_id
GROUP BY 1
ORDER BY 1;
