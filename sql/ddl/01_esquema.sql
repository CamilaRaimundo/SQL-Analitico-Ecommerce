-- Esquema das tabelas do dataset publico da Olist.
--
-- Fonte: Brazilian E-Commerce Public Dataset by Olist, no Kaggle.
-- Licenca: CC BY-NC-SA 4.0. Uso nao comercial, com atribuicao e com a mesma
-- licenca em obra derivada. Por isso os CSVs nao sao versionados aqui.
--
-- O esquema abaixo reproduz o do dataset original, com duas diferencas
-- deliberadas, ambas comentadas no lugar:
--   1. tipos declarados em vez de tudo como texto, porque o CSV nao tem tipo;
--   2. chave estrangeira declarada, que o CSV tambem nao tem.
--
-- A segunda importa mais do que parece. Sem chave declarada, uma consulta com
-- JOIN errado devolve numero plausivel e ninguem percebe. Com ela, o banco
-- recusa carregar pedido de cliente que nao existe.

DROP TABLE IF EXISTS olist_order_reviews CASCADE;
DROP TABLE IF EXISTS olist_order_payments CASCADE;
DROP TABLE IF EXISTS olist_order_items CASCADE;
DROP TABLE IF EXISTS olist_orders CASCADE;
DROP TABLE IF EXISTS olist_products CASCADE;
DROP TABLE IF EXISTS olist_sellers CASCADE;
DROP TABLE IF EXISTS olist_customers CASCADE;
DROP TABLE IF EXISTS olist_geolocation CASCADE;
DROP TABLE IF EXISTS product_category_translation CASCADE;

-- Cliente.
--
-- Atencao a uma pegadinha do dataset: customer_id muda a cada pedido, e quem
-- identifica a pessoa e customer_unique_id. Contar clientes por customer_id
-- da o numero de pedidos, nao o de pessoas, e esse e o erro mais comum de
-- quem usa esta base pela primeira vez. A consulta 14 trata disso.
CREATE TABLE olist_customers (
    customer_id              VARCHAR(32) PRIMARY KEY,
    customer_unique_id       VARCHAR(32) NOT NULL,
    customer_zip_code_prefix VARCHAR(5),
    customer_city            VARCHAR(80),
    customer_state           CHAR(2)
);

CREATE TABLE olist_sellers (
    seller_id              VARCHAR(32) PRIMARY KEY,
    seller_zip_code_prefix VARCHAR(5),
    seller_city            VARCHAR(80),
    seller_state           CHAR(2)
);

CREATE TABLE product_category_translation (
    product_category_name         VARCHAR(80) PRIMARY KEY,
    product_category_name_english VARCHAR(80)
);

CREATE TABLE olist_products (
    product_id                 VARCHAR(32) PRIMARY KEY,
    product_category_name      VARCHAR(80),
    product_name_lenght        INTEGER,
    product_description_lenght INTEGER,
    product_photos_qty         INTEGER,
    product_weight_g           INTEGER,
    product_length_cm          INTEGER,
    product_height_cm          INTEGER,
    product_width_cm           INTEGER
);

-- Pedido.
--
-- As cinco datas sao o que torna esta base boa para exercitar SQL de data:
-- compra, aprovacao, envio pela transportadora, entrega ao cliente e data
-- estimada. Atraso e a diferenca entre as duas ultimas, e nao entre a compra
-- e a entrega.
CREATE TABLE olist_orders (
    order_id                      VARCHAR(32) PRIMARY KEY,
    customer_id                   VARCHAR(32) NOT NULL REFERENCES olist_customers(customer_id),
    order_status                  VARCHAR(20) NOT NULL,
    order_purchase_timestamp      TIMESTAMP,
    order_approved_at             TIMESTAMP,
    order_delivered_carrier_date  TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP
);

-- Item do pedido.
--
-- A chave e composta por pedido e numero do item. Um pedido com tres
-- produtos tem tres linhas, e somar price sem cuidado conta o frete de cada
-- item separado, que e o certo: o freight_value e por item, nao por pedido.
CREATE TABLE olist_order_items (
    order_id            VARCHAR(32) NOT NULL REFERENCES olist_orders(order_id),
    order_item_id       INTEGER NOT NULL,
    product_id          VARCHAR(32) NOT NULL REFERENCES olist_products(product_id),
    seller_id           VARCHAR(32) NOT NULL REFERENCES olist_sellers(seller_id),
    shipping_limit_date TIMESTAMP,
    price               NUMERIC(10, 2) NOT NULL,
    freight_value       NUMERIC(10, 2) NOT NULL,
    PRIMARY KEY (order_id, order_item_id)
);

-- Pagamento.
--
-- Um pedido pode ter mais de um pagamento, por exemplo parte em voucher e
-- parte em cartao. Entao juntar pagamento com item no mesmo JOIN multiplica
-- as linhas e infla a receita. A consulta 18 mostra o tamanho do erro.
CREATE TABLE olist_order_payments (
    order_id             VARCHAR(32) NOT NULL REFERENCES olist_orders(order_id),
    payment_sequential   INTEGER NOT NULL,
    payment_type         VARCHAR(20),
    payment_installments INTEGER,
    payment_value        NUMERIC(10, 2),
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE TABLE olist_order_reviews (
    review_id               VARCHAR(32) NOT NULL,
    order_id                VARCHAR(32) NOT NULL REFERENCES olist_orders(order_id),
    review_score            INTEGER CHECK (review_score BETWEEN 1 AND 5),
    review_comment_title    TEXT,
    review_comment_message  TEXT,
    review_creation_date    TIMESTAMP,
    review_answer_timestamp TIMESTAMP,
    PRIMARY KEY (review_id, order_id)
);

-- Geolocalizacao por prefixo de CEP.
--
-- Nao tem chave primaria no dataset original: o mesmo prefixo aparece varias
-- vezes com coordenadas diferentes, porque um prefixo cobre varias ruas.
-- Usar esta tabela num JOIN direto multiplica linhas, e por isso ela entra
-- sempre agregada.
CREATE TABLE olist_geolocation (
    geolocation_zip_code_prefix VARCHAR(5),
    geolocation_lat             NUMERIC(12, 8),
    geolocation_lng             NUMERIC(12, 8),
    geolocation_city            VARCHAR(80),
    geolocation_state           CHAR(2)
);
