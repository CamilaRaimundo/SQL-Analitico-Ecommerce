-- 25. O erro do customer_id, medido.
--
-- Nivel: avancado pelo conceito. Esta consulta existe para provar um ponto.
--
-- T-SQL: igual ao PostgreSQL. A subconsulta no FROM precisa de apelido nos
-- dois bancos, e o erro de agrupar pelo id errado mede o mesmo tamanho.

WITH pelo_id_errado AS (
    SELECT
        COUNT(DISTINCT o.customer_id)                                AS clientes,
        COUNT(DISTINCT o.order_id)                                   AS pedidos
    FROM olist_orders o
    WHERE o.order_status = 'delivered'
),
pelo_id_certo AS (
    SELECT
        COUNT(DISTINCT c.customer_unique_id)                         AS clientes,
        COUNT(DISTINCT o.order_id)                                   AS pedidos
    FROM olist_orders o
    JOIN olist_customers c ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
),
recompra_errada AS (
    SELECT COUNT(*) AS repetiram
    FROM (
        SELECT o.customer_id
        FROM olist_orders o
        WHERE o.order_status = 'delivered'
        GROUP BY o.customer_id
        HAVING COUNT(DISTINCT o.order_id) > 1
    ) t
),
recompra_certa AS (
    SELECT COUNT(*) AS repetiram
    FROM (
        SELECT c.customer_unique_id
        FROM olist_orders o
        JOIN olist_customers c ON c.customer_id = o.customer_id
        WHERE o.order_status = 'delivered'
        GROUP BY c.customer_unique_id
        HAVING COUNT(DISTINCT o.order_id) > 1
    ) t
)
SELECT
    e.clientes                                           AS clientes_pelo_customer_id,
    ce.clientes                                          AS pessoas_pelo_unique_id,
    e.clientes - ce.clientes                             AS diferenca_na_contagem,
    re.repetiram                                         AS recorrentes_pelo_customer_id,
    rc.repetiram                                         AS recorrentes_pelo_unique_id,
    ROUND(100.0 * re.repetiram / NULLIF(e.clientes, 0), 3)   AS taxa_errada,
    ROUND(100.0 * rc.repetiram / NULLIF(ce.clientes, 0), 3)  AS taxa_certa
FROM pelo_id_errado e
CROSS JOIN pelo_id_certo ce
CROSS JOIN recompra_errada re
CROSS JOIN recompra_certa rc;
