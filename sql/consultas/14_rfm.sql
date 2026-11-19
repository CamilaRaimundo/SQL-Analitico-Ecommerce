-- 14. Segmentacao RFM.
--
-- Nivel: avancado. NTILE para dividir em quintis e montagem do score.
--
-- RFM significa recencia, frequencia e valor monetario. E a segmentacao mais
-- usada em varejo porque so precisa de dado transacional, que toda empresa
-- tem, e separa bem quem merece atencao de quem nao merece.
--
-- Detalhe que inverte tudo: em recencia, MENOS dias e melhor. Por isso o
-- NTILE de recencia ordena ASC enquanto os outros dois ordenam DESC. Errar
-- esse sinal troca os melhores clientes pelos piores no relatorio, e o erro
-- so apareceria quando a campanha de reativacao fosse disparada para quem
-- acabou de comprar.
--
-- A data de corte sai da propria base, e nao de CURRENT_DATE. O dataset da
-- Olist termina em 2018: usar a data de hoje faria todo mundo parecer
-- perdido, e a segmentacao perderia o sentido.

WITH base AS (
    SELECT
        c.customer_unique_id                           AS pessoa,
        MAX(o.order_purchase_timestamp)                AS ultima_compra,
        COUNT(DISTINCT o.order_id)                     AS frequencia,
        SUM(i.price + i.freight_value)                 AS valor
    FROM olist_orders o
    JOIN olist_customers c   ON c.customer_id = o.customer_id
    JOIN olist_order_items i ON i.order_id = o.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
),
referencia AS (
    SELECT MAX(ultima_compra) AS data_de_corte FROM base
),
com_recencia AS (
    SELECT
        b.pessoa,
        EXTRACT(EPOCH FROM (r.data_de_corte - b.ultima_compra))::INT / 86400
                                                       AS dias_sem_comprar,
        b.frequencia,
        b.valor
    FROM base b CROSS JOIN referencia r
),
scores AS (
    SELECT
        pessoa,
        dias_sem_comprar,
        frequencia,
        valor,
        NTILE(5) OVER (ORDER BY dias_sem_comprar ASC)  AS r,
        NTILE(5) OVER (ORDER BY frequencia DESC)       AS f,
        NTILE(5) OVER (ORDER BY valor DESC)            AS m
    FROM com_recencia
)
SELECT
    pessoa,
    dias_sem_comprar,
    frequencia,
    ROUND(valor, 2) AS valor,
    r,
    f,
    m,
    CONCAT(CAST(r AS VARCHAR), CAST(f AS VARCHAR), CAST(m AS VARCHAR)) AS rfm,
    CASE
        WHEN r <= 2 AND f <= 2 AND m <= 2 THEN 'campeao'
        WHEN r <= 2 AND m <= 2            THEN 'alto valor recente'
        WHEN r >= 4 AND f <= 2            THEN 'em risco'
        WHEN r >= 4                       THEN 'perdido'
        ELSE 'intermediario'
    END                                                                AS segmento
FROM scores
ORDER BY valor DESC;
