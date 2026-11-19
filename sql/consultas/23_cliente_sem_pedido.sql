-- 23. Ha cliente cadastrado sem pedido entregue?
--
-- Nivel: intermediario. LEFT JOIN com filtro de nulo, o padrao anti-join.
--
-- Este padrao responde "o que existe de um lado e nao do outro", e e o jeito
-- de encontrar buraco de integridade numa base.
--
-- A alternativa com NOT IN tem uma armadilha seria: se a subconsulta devolver
-- qualquer NULL, NOT IN devolve conjunto vazio sem avisar. NOT EXISTS e
-- LEFT JOIN com IS NULL nao tem esse problema, e por isso sao preferiveis.

SELECT
    COUNT(*)                                                       AS clientes_sem_pedido_entregue,
    COUNT(DISTINCT c.customer_unique_id)                           AS pessoas_distintas,
    COUNT(DISTINCT c.customer_state)                               AS estados_envolvidos
FROM olist_customers c
LEFT JOIN olist_orders o
       ON o.customer_id = c.customer_id
      AND o.order_status = 'delivered'
WHERE o.order_id IS NULL;
