-- 18. O erro de JOIN que infla a receita, medido.
--
-- Nivel: avancado. Esta consulta existe para ensinar, nao para reportar.
--
-- Um pedido pode ter varios itens E varios pagamentos. Juntar as duas tabelas
-- no mesmo JOIN faz o banco produzir o produto cartesiano dentro de cada
-- pedido: um pedido com 3 itens e 2 pagamentos vira 6 linhas, e qualquer soma
-- fica multiplicada.
--
-- Isso chama fan-out, e e o erro de SQL analitico que mais passa batido,
-- porque o resultado nao da erro: so fica maior. Um relatorio de receita
-- inflado nao parece quebrado, parece um bom mes.
--
-- A consulta calcula a receita dos tres jeitos e mostra o tamanho do estrago.
-- A forma certa e agregar cada tabela separadamente antes de juntar.

WITH
-- Forma errada: junta item e pagamento de uma vez.
errado AS (
    SELECT SUM(i.price + i.freight_value) AS receita
    FROM olist_orders o
    JOIN olist_order_items i    ON i.order_id = o.order_id
    JOIN olist_order_payments p ON p.order_id = o.order_id
    WHERE o.order_status = 'delivered'
),
-- Forma certa: agrega antes de juntar.
itens_por_pedido AS (
    SELECT order_id, SUM(price + freight_value) AS valor
    FROM olist_order_items
    GROUP BY order_id
),
certo AS (
    SELECT SUM(ip.valor) AS receita
    FROM olist_orders o
    JOIN itens_por_pedido ip ON ip.order_id = o.order_id
    WHERE o.order_status = 'delivered'
),
-- Terceira referencia: o que foi de fato pago, pela tabela de pagamento.
-- Nao bate exatamente com o valor dos itens, e nao deveria mesmo: ha
-- diferenca de arredondamento e de voucher no dataset original.
pago AS (
    SELECT SUM(p.payment_value) AS receita
    FROM olist_orders o
    JOIN olist_order_payments p ON p.order_id = o.order_id
    WHERE o.order_status = 'delivered'
)
SELECT
    ROUND(c.receita, 2)                                       AS receita_correta,
    ROUND(e.receita, 2)                                       AS receita_inflada,
    ROUND(pg.receita, 2)                                      AS valor_pago,
    ROUND(e.receita - c.receita, 2)                           AS diferenca,
    ROUND(100.0 * (e.receita - c.receita) / c.receita, 2)     AS percentual_de_inflacao
FROM certo c CROSS JOIN errado e CROSS JOIN pago pg;
