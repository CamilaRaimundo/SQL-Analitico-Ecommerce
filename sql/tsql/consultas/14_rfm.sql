-- 14. Segmentacao RFM.
--
-- Nivel: avancado. NTILE para dividir em quintis e montagem do score.
--
-- T-SQL: os dias sem comprar saem de DATEDIFF_BIG(SECOND, ...) dividido por
-- 86400 em aritmetica inteira, que e o mesmo truncamento do ::INT / 86400
-- do PostgreSQL. DATEDIFF(DAY, ...) daria outro numero: ele conta quantas
-- meias-noites foram cruzadas, e nao quantos dias inteiros passaram.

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
        CAST(DATEDIFF_BIG(SECOND, b.ultima_compra, r.data_de_corte) / 86400 AS INT)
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
    CONCAT(CAST(r AS VARCHAR(1)), CAST(f AS VARCHAR(1)), CAST(m AS VARCHAR(1))) AS rfm,
    CASE
        WHEN r <= 2 AND f <= 2 AND m <= 2 THEN 'campeao'
        WHEN r <= 2 AND m <= 2            THEN 'alto valor recente'
        WHEN r >= 4 AND f <= 2            THEN 'em risco'
        WHEN r >= 4                       THEN 'perdido'
        ELSE 'intermediario'
    END                                                                AS segmento
FROM scores
ORDER BY valor DESC;
