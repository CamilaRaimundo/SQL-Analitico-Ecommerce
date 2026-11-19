-- Receita por mes e estado, pronta para o Power BI.
--
-- Construida sobre a view de pedido consolidado, e nao sobre as tabelas
-- cruas: assim a regra de "o que e receita" mora num lugar so. Se amanha a
-- empresa decidir contar pedido enviado como receita, muda a view de baixo e
-- esta acompanha.

CREATE OR REPLACE VIEW vw_receita_mensal AS
SELECT
    DATE_TRUNC('month', comprado_em)::DATE     AS mes,
    estado_do_cliente                          AS estado,
    COUNT(*)                                   AS pedidos,
    SUM(itens)                                 AS itens,
    ROUND(SUM(valor_produto), 2)               AS receita_produto,
    ROUND(SUM(valor_frete), 2)                 AS receita_frete,
    ROUND(SUM(valor_total), 2)                 AS receita_total,
    ROUND(AVG(valor_total), 2)                 AS ticket_medio,
    ROUND(AVG(nota_media), 3)                  AS nota_media,
    SUM(CASE WHEN atrasou THEN 1 ELSE 0 END)   AS atrasados
FROM vw_pedido_consolidado
WHERE status = 'delivered'
GROUP BY 1, 2;
