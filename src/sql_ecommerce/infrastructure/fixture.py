"""Base de teste com o esquema da Olist e valores conhecidos.

Por que ela existe. O dataset da Olist esta no Kaggle sob CC BY-NC-SA 4.0, e
baixar exige conta. Redistribuir os CSVs aqui seria possivel pela licenca,
mas obrigaria a mesma licenca no repositorio inteiro, e sao 120 MB que nao
cabem num repositorio de portfolio.

Entao os testes rodam contra esta base, que reproduz o esquema exato e tem
valores escolhidos a mao. Isso e melhor que testar contra o dataset real por
um motivo que nao e so pratico: num dataset de 100 mil pedidos, ninguem sabe
qual deveria ser a resposta certa de cada consulta. Numa base de 8 pedidos
montada de proposito, da para calcular o resultado esperado no papel.

A base foi desenhada para exercitar o que cada consulta tem de dificil:

- uma pessoa com dois customer_id diferentes, para as consultas 12 e 25;
- um pedido com tres itens, para o ticket medio nao ser o preco do item;
- um pedido com dois pagamentos, para a consulta 18 medir o fan-out;
- pedido cancelado, que nao pode entrar na receita;
- pedido entregue com atraso e outro adiantado;
- produto sem categoria cadastrada;
- cliente sem nenhum pedido entregue;
- vendedor no mesmo estado do cliente e vendedor em outro estado.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

NOME_DE_TABELA = re.compile(r"^[a-z][a-z0-9_]{0,62}$")

if TYPE_CHECKING:
    import duckdb

_EMPACOTADA = Path(__file__).resolve().parents[1] / "sql"
# Mesma regra do executor: a copia dentro do pacote quando instalado, a pasta
# da raiz quando roda no proprio repositorio.
PASTA_SQL = _EMPACOTADA if _EMPACOTADA.is_dir() else Path(__file__).resolve().parents[3] / "sql"


def _dt(texto: str) -> datetime:
    return datetime.fromisoformat(texto)


@dataclass(frozen=True)
class BaseDeTeste:
    """As nove tabelas, mais os totais calculados a mao."""

    customers: pd.DataFrame
    sellers: pd.DataFrame
    products: pd.DataFrame
    translation: pd.DataFrame
    orders: pd.DataFrame
    order_items: pd.DataFrame
    order_payments: pd.DataFrame
    order_reviews: pd.DataFrame
    geolocation: pd.DataFrame

    def como_dicionario(self) -> dict[str, pd.DataFrame]:
        return {
            "olist_customers": self.customers,
            "olist_sellers": self.sellers,
            "olist_products": self.products,
            "product_category_translation": self.translation,
            "olist_orders": self.orders,
            "olist_order_items": self.order_items,
            "olist_order_payments": self.order_payments,
            "olist_order_reviews": self.order_reviews,
            "olist_geolocation": self.geolocation,
        }


# Valores conferidos a mao a partir das tabelas abaixo. Estes numeros sao a
# referencia dos testes: se uma consulta mudar de resultado, ou a consulta
# quebrou ou a base mudou, e nos dois casos alguem precisa olhar.
#
# Pedidos entregues: 6 (ord-01 a ord-06). Cancelado: ord-07. Processando:
# ord-08. Cliente cli-07 nao tem pedido entregue.
ESPERADO = {
    "pedidos_entregues": 6,
    "pedidos_totais": 8,
    # SP: ord-01 (100+50+30 produto, 10+5+3 frete = 180+18=198)
    #     ord-02 (200 produto, 20 frete = 220)
    #     ord-06 (80 produto, 8 frete = 88)
    "receita_sp": 506.00,
    # RJ: ord-03 (150+25=175) e ord-05 (90+9=99)
    "receita_rj": 274.00,
    # MG: ord-04 (300+30=330)
    "receita_mg": 330.00,
    "receita_total": 1110.00,
    "receita_produto_total": 1000.00,
    "receita_frete_total": 110.00,
    # 1110 / 6 pedidos
    "ticket_medio": 185.00,
    # pes-01 tem ord-01 e ord-02 (via cli-01 e cli-02, mesmo unique_id)
    "pessoas_distintas": 5,
    "pessoas_com_recompra": 1,
    "taxa_de_recompra": 20.00,
    # Pelo customer_id errado: 6 clientes, nenhum com mais de um pedido
    "clientes_pelo_customer_id": 6,
    "recorrentes_pelo_customer_id": 0,
    # ord-01 tem 3 itens, ord-02 tem 2 pagamentos
    "itens_do_ord_01": 3,
    "pagamentos_do_ord_02": 2,
}


def montar() -> BaseDeTeste:
    """Monta as nove tabelas."""
    customers = pd.DataFrame(
        [
            # cli-01 e cli-02 sao a MESMA pessoa com dois customer_id. Esta e
            # a situacao que derruba quem agrupa pelo id errado.
            ("cli-01", "pes-01", "01310", "sao paulo", "SP"),
            ("cli-02", "pes-01", "01310", "sao paulo", "SP"),
            ("cli-03", "pes-02", "20040", "rio de janeiro", "RJ"),
            ("cli-04", "pes-03", "30130", "belo horizonte", "MG"),
            ("cli-05", "pes-04", "20040", "rio de janeiro", "RJ"),
            ("cli-06", "pes-05", "01310", "sao paulo", "SP"),
            # Sem pedido entregue: existe para a consulta 23 ter o que achar.
            ("cli-07", "pes-06", "80010", "curitiba", "PR"),
            ("cli-08", "pes-07", "01310", "sao paulo", "SP"),
        ],
        columns=[
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ],
    )

    sellers = pd.DataFrame(
        [
            ("ven-01", "01310", "sao paulo", "SP"),
            ("ven-02", "20040", "rio de janeiro", "RJ"),
            ("ven-03", "80010", "curitiba", "PR"),
        ],
        columns=["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
    )

    products = pd.DataFrame(
        [
            ("pro-01", "eletronicos", 40, 300, 3, 500, 20, 10, 15),
            ("pro-02", "eletronicos", 35, 250, 2, 300, 15, 8, 12),
            ("pro-03", "moveis", 50, 400, 5, 8000, 100, 60, 80),
            ("pro-04", "livros", 30, 200, 1, 400, 20, 3, 14),
            # Sem categoria: a consulta 24 mede o tamanho deste buraco.
            ("pro-05", None, 25, 150, 1, 200, 10, 5, 10),
        ],
        columns=[
            "product_id",
            "product_category_name",
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ],
    )

    translation = pd.DataFrame(
        [
            ("eletronicos", "electronics"),
            ("moveis", "furniture"),
            # "livros" nao tem traducao de proposito: a consulta 4 usa LEFT
            # JOIN e precisa provar que a categoria nao some do relatorio.
        ],
        columns=["product_category_name", "product_category_name_english"],
    )

    orders = pd.DataFrame(
        [
            # entregue no prazo, 3 itens
            (
                "ord-01",
                "cli-01",
                "delivered",
                _dt("2018-01-10 10:00"),
                _dt("2018-01-10 10:30"),
                _dt("2018-01-11 08:00"),
                _dt("2018-01-15 14:00"),
                _dt("2018-01-20 00:00"),
            ),
            # entregue, mesma pessoa de ord-01, 2 pagamentos
            (
                "ord-02",
                "cli-02",
                "delivered",
                _dt("2018-02-05 15:00"),
                _dt("2018-02-05 15:20"),
                _dt("2018-02-06 09:00"),
                _dt("2018-02-12 11:00"),
                _dt("2018-02-15 00:00"),
            ),
            # entregue COM ATRASO de 5 dias
            (
                "ord-03",
                "cli-03",
                "delivered",
                _dt("2018-02-10 09:00"),
                _dt("2018-02-10 09:15"),
                _dt("2018-02-11 10:00"),
                _dt("2018-02-25 16:00"),
                _dt("2018-02-20 00:00"),
            ),
            # entregue bem adiantado
            (
                "ord-04",
                "cli-04",
                "delivered",
                _dt("2018-03-01 11:00"),
                _dt("2018-03-01 11:10"),
                _dt("2018-03-02 08:00"),
                _dt("2018-03-05 10:00"),
                _dt("2018-03-25 00:00"),
            ),
            (
                "ord-05",
                "cli-05",
                "delivered",
                _dt("2018-03-15 14:00"),
                _dt("2018-03-15 14:30"),
                _dt("2018-03-16 09:00"),
                _dt("2018-03-22 13:00"),
                _dt("2018-03-28 00:00"),
            ),
            (
                "ord-06",
                "cli-06",
                "delivered",
                _dt("2018-04-02 08:00"),
                _dt("2018-04-02 08:40"),
                _dt("2018-04-03 07:00"),
                _dt("2018-04-09 15:00"),
                _dt("2018-04-12 00:00"),
            ),
            # cancelado: nao pode entrar em nenhuma conta de receita
            (
                "ord-07",
                "cli-08",
                "canceled",
                _dt("2018-04-10 10:00"),
                None,
                None,
                None,
                _dt("2018-04-20 00:00"),
            ),
            # ainda processando
            (
                "ord-08",
                "cli-08",
                "processing",
                _dt("2018-04-15 10:00"),
                _dt("2018-04-15 10:05"),
                None,
                None,
                _dt("2018-04-25 00:00"),
            ),
        ],
        columns=[
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
    )

    order_items = pd.DataFrame(
        [
            # ord-01 com tres itens: o ticket do pedido nao e o preco do item
            ("ord-01", 1, "pro-01", "ven-01", _dt("2018-01-12 00:00"), 100.00, 10.00),
            ("ord-01", 2, "pro-02", "ven-01", _dt("2018-01-12 00:00"), 50.00, 5.00),
            ("ord-01", 3, "pro-04", "ven-02", _dt("2018-01-12 00:00"), 30.00, 3.00),
            ("ord-02", 1, "pro-03", "ven-01", _dt("2018-02-08 00:00"), 200.00, 20.00),
            ("ord-03", 1, "pro-01", "ven-02", _dt("2018-02-14 00:00"), 150.00, 25.00),
            ("ord-04", 1, "pro-03", "ven-03", _dt("2018-03-04 00:00"), 300.00, 30.00),
            ("ord-05", 1, "pro-02", "ven-02", _dt("2018-03-18 00:00"), 90.00, 9.00),
            ("ord-06", 1, "pro-05", "ven-01", _dt("2018-04-05 00:00"), 80.00, 8.00),
            ("ord-07", 1, "pro-01", "ven-01", _dt("2018-04-13 00:00"), 500.00, 50.00),
            ("ord-08", 1, "pro-02", "ven-01", _dt("2018-04-18 00:00"), 60.00, 6.00),
        ],
        columns=[
            "order_id",
            "order_item_id",
            "product_id",
            "seller_id",
            "shipping_limit_date",
            "price",
            "freight_value",
        ],
    )

    order_payments = pd.DataFrame(
        [
            ("ord-01", 1, "credit_card", 3, 198.00),
            # ord-02 pago em duas partes: com ord-02 tendo 1 item, o JOIN
            # errado da consulta 18 duplica a receita dele.
            ("ord-02", 1, "voucher", 1, 20.00),
            ("ord-02", 2, "credit_card", 2, 200.00),
            ("ord-03", 1, "boleto", 1, 175.00),
            ("ord-04", 1, "credit_card", 10, 330.00),
            ("ord-05", 1, "credit_card", 1, 99.00),
            ("ord-06", 1, "debit_card", 1, 88.00),
            ("ord-07", 1, "credit_card", 5, 550.00),
            ("ord-08", 1, "boleto", 1, 66.00),
        ],
        columns=[
            "order_id",
            "payment_sequential",
            "payment_type",
            "payment_installments",
            "payment_value",
        ],
    )

    order_reviews = pd.DataFrame(
        [
            (
                "rev-01",
                "ord-01",
                5,
                None,
                "chegou antes",
                _dt("2018-01-16 00:00"),
                _dt("2018-01-17 00:00"),
            ),
            ("rev-02", "ord-02", 4, None, None, _dt("2018-02-13 00:00"), _dt("2018-02-14 00:00")),
            # nota baixa no pedido que atrasou
            (
                "rev-03",
                "ord-03",
                1,
                "atrasou",
                "demorou demais",
                _dt("2018-02-26 00:00"),
                _dt("2018-02-27 00:00"),
            ),
            ("rev-04", "ord-04", 5, None, None, _dt("2018-03-06 00:00"), _dt("2018-03-07 00:00")),
            ("rev-05", "ord-05", 3, None, None, _dt("2018-03-23 00:00"), _dt("2018-03-24 00:00")),
            ("rev-06", "ord-06", 4, None, None, _dt("2018-04-10 00:00"), _dt("2018-04-11 00:00")),
        ],
        columns=[
            "review_id",
            "order_id",
            "review_score",
            "review_comment_title",
            "review_comment_message",
            "review_creation_date",
            "review_answer_timestamp",
        ],
    )

    # Prefixo repetido de proposito: no dataset original a mesma faixa de CEP
    # aparece varias vezes, e por isso esta tabela nunca entra em JOIN direto.
    geolocation = pd.DataFrame(
        [
            ("01310", -23.561, -46.656, "sao paulo", "SP"),
            ("01310", -23.562, -46.657, "sao paulo", "SP"),
            ("20040", -22.903, -43.176, "rio de janeiro", "RJ"),
            ("30130", -19.920, -43.937, "belo horizonte", "MG"),
            ("80010", -25.428, -49.273, "curitiba", "PR"),
        ],
        columns=[
            "geolocation_zip_code_prefix",
            "geolocation_lat",
            "geolocation_lng",
            "geolocation_city",
            "geolocation_state",
        ],
    )

    return BaseDeTeste(
        customers=customers,
        sellers=sellers,
        products=products,
        translation=translation,
        orders=orders,
        order_items=order_items,
        order_payments=order_payments,
        order_reviews=order_reviews,
        geolocation=geolocation,
    )


def carregar_no_duckdb(conexao: duckdb.DuckDBPyConnection) -> BaseDeTeste:
    """Cria as tabelas no DuckDB a partir da base de teste.

    O DuckDB le DataFrame registrado por nome, entao nao precisa de INSERT.
    Isso deixa o teste rapido e sem SQL de carga para manter.
    """
    base = montar()
    for nome, df in base.como_dicionario().items():
        # O nome vem das chaves fixas da base, não de entrada. A conferência é
        # defesa em profundidade: identificador fora do padrão nunca chega ao SQL.
        if not NOME_DE_TABELA.fullmatch(nome):
            raise ValueError(f"nome de tabela inválido: {nome!r}")
        conexao.register(f"_{nome}", df)
        conexao.execute(f"CREATE OR REPLACE TABLE {nome} AS SELECT * FROM _{nome}")  # nosec B608
    return base
