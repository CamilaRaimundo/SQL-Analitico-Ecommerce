-- 25. O erro do customer_id, medido.
--
-- Nivel: avancado pelo conceito. Esta consulta existe para provar um ponto.
--
-- A consulta 12 avisa que customer_id muda a cada pedido e que quem
-- identifica a pessoa e customer_unique_id. Aqui o erro e cometido de
-- proposito, ao lado da forma certa, para medir o tamanho da diferenca.
--
-- Por que isso vale um arquivo inteiro: este e o retrato do erro que nao
-- levanta excecao. O SQL roda, devolve um numero redondo, e o numero esta
-- errado. Quem olhar a taxa de recompra calculada pelo customer_id vai
-- concluir que a empresa nao tem cliente recorrente e pode cancelar um
-- programa de fidelidade com base nisso.
--
-- E o tipo de coisa que separa quem escreve SQL de quem entende a base.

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
