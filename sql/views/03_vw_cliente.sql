-- Uma linha por pessoa, com o que RFM precisa.
--
-- Agrupa por customer_unique_id e nao por customer_id. Esta view existe
-- justamente para que ninguem mais precise lembrar dessa diferenca.

CREATE OR REPLACE VIEW vw_cliente AS
SELECT
    pessoa,
    MIN(estado_do_cliente)                     AS estado,
    COUNT(*)                                   AS pedidos,
    MIN(comprado_em)                           AS primeira_compra,
    MAX(comprado_em)                           AS ultima_compra,
    ROUND(SUM(valor_total), 2)                 AS valor_total,
    ROUND(AVG(valor_total), 2)                 AS ticket_medio,
    ROUND(AVG(nota_media), 3)                  AS nota_media
FROM vw_pedido_consolidado
WHERE status = 'delivered'
GROUP BY pessoa;
