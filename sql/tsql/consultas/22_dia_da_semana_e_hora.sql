-- 22. Em que dia e hora as pessoas compram?
--
-- Nivel: intermediario. Extracao de partes de data.
--
-- T-SQL: DATEPART(WEEKDAY, x) depende do SET DATEFIRST da sessao, que muda
-- com o idioma do login. A conta (DATEPART(WEEKDAY, x) + @@DATEFIRST - 1) % 7
-- devolve sempre 0 para domingo, como o EXTRACT(DOW) do PostgreSQL, seja
-- qual for a configuracao. E a hora e inteira, entao a media precisa de
-- conversao para nao truncar.

SELECT
    d.dia_da_semana,
    CASE d.dia_da_semana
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
    ROUND(AVG(CAST(DATEPART(HOUR, o.order_purchase_timestamp) AS DECIMAL(18, 4))), 1)
                                                                AS hora_media
FROM olist_orders o
CROSS APPLY (
    SELECT (DATEPART(WEEKDAY, o.order_purchase_timestamp) + @@DATEFIRST - 1) % 7
        AS dia_da_semana
) d
WHERE o.order_status = 'delivered'
GROUP BY d.dia_da_semana
ORDER BY d.dia_da_semana;
