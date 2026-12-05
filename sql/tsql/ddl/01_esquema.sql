-- Esquema da Olist em T-SQL (SQL Server 2022).
--
-- Mesmas tabelas, colunas e chaves de sql/ddl/01_esquema.sql. O que muda:
--
--   1. TIMESTAMP vira DATETIME2(0). No SQL Server, TIMESTAMP nao e data: e
--      sinonimo de ROWVERSION, um contador binario de versao da linha. Copiar
--      o DDL do PostgreSQL sem trocar o tipo cria a tabela sem erro e quebra
--      na primeira carga.
--   2. TEXT vira VARCHAR(MAX). TEXT ainda existe no SQL Server, mas esta
--      descontinuado e nao aceita boa parte das funcoes de texto.
--   3. DROP TABLE nao tem CASCADE. A ordem de apagar precisa respeitar as
--      chaves: primeiro quem aponta, depois quem e apontado.

DROP TABLE IF EXISTS olist_order_reviews;
DROP TABLE IF EXISTS olist_order_payments;
DROP TABLE IF EXISTS olist_order_items;
DROP TABLE IF EXISTS olist_orders;
DROP TABLE IF EXISTS olist_products;
DROP TABLE IF EXISTS olist_sellers;
DROP TABLE IF EXISTS olist_customers;
DROP TABLE IF EXISTS olist_geolocation;
DROP TABLE IF EXISTS product_category_translation;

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
    product_name_lenght        INT,
    product_description_lenght INT,
    product_photos_qty         INT,
    product_weight_g           INT,
    product_length_cm          INT,
    product_height_cm          INT,
    product_width_cm           INT
);

CREATE TABLE olist_orders (
    order_id                      VARCHAR(32) PRIMARY KEY,
    customer_id                   VARCHAR(32) NOT NULL REFERENCES olist_customers(customer_id),
    order_status                  VARCHAR(20) NOT NULL,
    order_purchase_timestamp      DATETIME2(0),
    order_approved_at             DATETIME2(0),
    order_delivered_carrier_date  DATETIME2(0),
    order_delivered_customer_date DATETIME2(0),
    order_estimated_delivery_date DATETIME2(0)
);

CREATE TABLE olist_order_items (
    order_id            VARCHAR(32) NOT NULL REFERENCES olist_orders(order_id),
    order_item_id       INT NOT NULL,
    product_id          VARCHAR(32) NOT NULL REFERENCES olist_products(product_id),
    seller_id           VARCHAR(32) NOT NULL REFERENCES olist_sellers(seller_id),
    shipping_limit_date DATETIME2(0),
    price               NUMERIC(10, 2) NOT NULL,
    freight_value       NUMERIC(10, 2) NOT NULL,
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE olist_order_payments (
    order_id             VARCHAR(32) NOT NULL REFERENCES olist_orders(order_id),
    payment_sequential   INT NOT NULL,
    payment_type         VARCHAR(20),
    payment_installments INT,
    payment_value        NUMERIC(10, 2),
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE TABLE olist_order_reviews (
    review_id               VARCHAR(32) NOT NULL,
    order_id                VARCHAR(32) NOT NULL REFERENCES olist_orders(order_id),
    review_score            INT CHECK (review_score BETWEEN 1 AND 5),
    review_comment_title    VARCHAR(MAX),
    review_comment_message  VARCHAR(MAX),
    review_creation_date    DATETIME2(0),
    review_answer_timestamp DATETIME2(0),
    PRIMARY KEY (review_id, order_id)
);

CREATE TABLE olist_geolocation (
    geolocation_zip_code_prefix VARCHAR(5),
    geolocation_lat             NUMERIC(12, 8),
    geolocation_lng             NUMERIC(12, 8),
    geolocation_city            VARCHAR(80),
    geolocation_state           CHAR(2)
);
