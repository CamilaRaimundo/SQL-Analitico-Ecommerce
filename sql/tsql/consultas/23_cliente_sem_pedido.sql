-- 23. Ha cliente cadastrado sem pedido entregue?
--
-- Nivel: intermediario. LEFT JOIN com filtro de nulo, o padrao anti-join.
--
-- T-SQL: igual ao PostgreSQL. A armadilha do NOT IN com NULL vale nos dois.

SELECT
    COUNT(*)                                                       AS clientes_sem_pedido_entregue,
    COUNT(DISTINCT c.customer_unique_id)                           AS pessoas_distintas,
    COUNT(DISTINCT c.customer_state)                               AS estados_envolvidos
FROM olist_customers c
LEFT JOIN olist_orders o
       ON o.customer_id = c.customer_id
      AND o.order_status = 'delivered'
WHERE o.order_id IS NULL;
