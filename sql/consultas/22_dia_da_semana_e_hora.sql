-- 22. Em que dia e hora as pessoas compram?
--
-- Nivel: intermediario. Extracao de partes de data.
--
-- Serve para decidir quando disparar campanha e quando escalar atendimento.
--
-- O EXTRACT(DOW) do PostgreSQL devolve 0 para domingo. O mapa de nome fica
-- explicito na consulta porque numero de dia da semana e a coisa que mais
-- muda entre bancos: no SQL Server a mesma funcao comeca em 1.

SELECT
    EXTRACT(DOW FROM o.order_purchase_timestamp)::INT           AS dia_da_semana,
    CASE EXTRACT(DOW FROM o.order_purchase_timestamp)::INT
        WHEN 0 THEN 'domingo'
        WHEN 1 THEN 'segunda'
        WHEN 2 THEN 'terca'
        WHEN 3 THEN 'quarta'
        WHEN 4 THEN 'quinta'
        WHEN 5 THEN 'sexta'
        WHEN 6 THEN 'sabado'
    END                                                         AS nome_do_dia,
    COUNT(*)                                                    AS pedidos,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)          AS percentual,
    ROUND(AVG(EXTRACT(HOUR FROM o.order_purchase_timestamp)), 1) AS hora_media
FROM olist_orders o
WHERE o.order_status = 'delivered'
GROUP BY 1, 2
ORDER BY 1;
