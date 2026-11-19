-- Indices das colunas que aparecem em filtro e em JOIN.
--
-- Nenhum indice aqui foi criado por palpite. A escolha veio de olhar quais
-- colunas aparecem no WHERE e no JOIN das 25 consultas, e o efeito de cada um
-- esta medido em docs/otimizacao.md com EXPLAIN ANALYZE antes e depois.
--
-- Vale dizer o que indice NAO resolve, porque isso tambem e pergunta de
-- entrevista: ele acelera leitura e atrasa escrita, ocupa espaco, e nao
-- ajuda em consulta que le a tabela inteira de qualquer jeito. Numa base
-- pequena o planejador costuma ignora-lo e fazer varredura sequencial, que e
-- mais rapido mesmo.

-- Filtro mais repetido do projeto: order_status = 'delivered'.
--
-- Indice parcial, e nao indice comum na coluna inteira. A razao: 97% dos
-- pedidos do dataset estao como delivered, entao um indice na coluna toda
-- nao separa quase nada e o planejador ignora. O indice parcial so guarda as
-- linhas que interessam e fica pequeno.
CREATE INDEX IF NOT EXISTS ix_orders_entregues
    ON olist_orders (order_id)
    WHERE order_status = 'delivered';

-- JOIN de pedido com cliente, presente em quase toda consulta.
CREATE INDEX IF NOT EXISTS ix_orders_customer
    ON olist_orders (customer_id);

-- A coluna que identifica a pessoa de verdade. Usada no agrupamento das
-- consultas de recompra, coorte e RFM.
CREATE INDEX IF NOT EXISTS ix_customers_unique
    ON olist_customers (customer_unique_id);

-- Filtro e agrupamento por estado.
CREATE INDEX IF NOT EXISTS ix_customers_estado
    ON olist_customers (customer_state);

-- JOIN de item com pedido. A chave primaria ja cobre (order_id,
-- order_item_id), e o PostgreSQL consegue usar o prefixo dela para buscar por
-- order_id. Entao este indice seria redundante e nao foi criado de proposito.
-- Fica o comentario para quem for procurar por ele.

-- JOIN de item com produto e com vendedor, que a chave primaria nao cobre.
CREATE INDEX IF NOT EXISTS ix_items_product
    ON olist_order_items (product_id);

CREATE INDEX IF NOT EXISTS ix_items_seller
    ON olist_order_items (seller_id);

-- Agrupamento por mes nas consultas de serie temporal.
--
-- Indice sobre expressao, e nao sobre a coluna: DATE_TRUNC no WHERE ou no
-- GROUP BY impede o uso de um indice comum, porque o banco nao sabe que a
-- funcao preserva a ordem. Declarando a expressao, ele passa a saber.
CREATE INDEX IF NOT EXISTS ix_orders_mes
    ON olist_orders (DATE_TRUNC('month', order_purchase_timestamp));

-- Agrupamento por categoria.
CREATE INDEX IF NOT EXISTS ix_products_categoria
    ON olist_products (product_category_name);

-- Nota da avaliacao, usada em filtro de nota baixa.
CREATE INDEX IF NOT EXISTS ix_reviews_score
    ON olist_order_reviews (review_score);

-- Atualiza a estatistica do planejador.
--
-- Sem isto o PostgreSQL continua decidindo o plano com a estimativa antiga,
-- de quando a tabela estava vazia, e pode ignorar os indices recem-criados.
-- Esquecer esse passo e o motivo mais comum de "criei o indice e nao mudou
-- nada".
ANALYZE olist_orders;
ANALYZE olist_customers;
ANALYZE olist_order_items;
ANALYZE olist_order_payments;
ANALYZE olist_order_reviews;
ANALYZE olist_products;
ANALYZE olist_sellers;
