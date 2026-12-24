"""Base grande, para medir desempenho de verdade.

A base de teste tem 8 pedidos: ela serve para conferir resultado, nao para
medir indice. Num volume desses, o PostgreSQL ignora qualquer indice e faz
varredura sequencial, porque ler a tabela inteira e mais rapido.

Entao, para a secao de otimizacao fazer sentido, e preciso volume. Esta
funcao gera uma base com o mesmo esquema e proporcoes parecidas com as do
dataset real da Olist, no tamanho que for pedido.

As proporcoes abaixo vieram do dataset original: cerca de 97% dos pedidos
entregues, pouco mais de um item por pedido, e recompra baixa.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

import pandas as pd

from shared.registro import obter
from shared.semente import Semente

NOME_DE_TABELA = re.compile(r"^[a-z][a-z0-9_]{0,62}$")

if TYPE_CHECKING:
    import duckdb
    from sqlalchemy import Engine

_log = obter("sql_ecommerce.escala")

# Proporcoes observadas no dataset da Olist.
FRACAO_ENTREGUE = 0.97
FRACAO_RECOMPRA = 0.03
ITENS_POR_PEDIDO = (1, 1, 1, 1, 2, 2, 3)  # sorteio simples com peso implicito

ESTADOS = ("SP", "RJ", "MG", "RS", "PR", "SC", "BA", "GO", "PE", "CE")

# Peso aproximado de cada estado no dataset real: SP concentra cerca de 42%.
# Os valores sao normalizados em _normalizar antes do uso. Isso nao e
# preciosismo: a primeira versao somava 0,94 e o numpy recusou o sorteio
# inteiro com uma mensagem que nao dizia qual lista estava errada.
PESO_ESTADO = (0.42, 0.13, 0.12, 0.054, 0.05, 0.036, 0.034, 0.04, 0.03, 0.03)
PESO_STATUS = (0.97, 0.01, 0.008, 0.007, 0.005)
PESO_NOTA = (0.11, 0.03, 0.08, 0.19, 0.59)
PESO_PAGAMENTO = (0.74, 0.19, 0.05, 0.02)


def _normalizar(pesos: tuple[float, ...]) -> list[float]:
    """Faz os pesos somarem exatamente 1.

    O numpy exige soma 1 e recusa o sorteio com erro que nao diz qual lista
    estava errada. Normalizar aqui evita esse tropeco a cada ajuste de
    proporcao, e mantem a proporcao relativa entre os valores escritos acima.
    """
    total = sum(pesos)
    if total <= 0:
        raise ValueError(f"pesos somam {total}, precisa ser positivo")
    return [peso / total for peso in pesos]


CATEGORIAS = (
    "cama_mesa_banho",
    "beleza_saude",
    "esporte_lazer",
    "moveis_decoracao",
    "informatica_acessorios",
    "utilidades_domesticas",
    "relogios_presentes",
    "telefonia",
    "ferramentas_jardim",
    "automotivo",
)

STATUS = ("delivered", "shipped", "canceled", "processing", "invoiced")


@dataclass(frozen=True)
class BaseEmEscala:
    tabelas: dict[str, pd.DataFrame]

    @property
    def total_de_pedidos(self) -> int:
        return len(self.tabelas["olist_orders"])

    @property
    def total_de_itens(self) -> int:
        return len(self.tabelas["olist_order_items"])


def gerar(pedidos: int = 50_000, semente: Semente | None = None) -> BaseEmEscala:
    """Gera uma base com o esquema da Olist no tamanho pedido."""
    semente = semente or Semente()
    rng = semente.derivar("escala").numpy()

    # Clientes. Parte deles compra de novo, e nesse caso ganha um segundo
    # customer_id com o mesmo customer_unique_id, que e como o dataset real
    # se comporta.
    pessoas = int(pedidos * (1 - FRACAO_RECOMPRA))
    estados_das_pessoas = rng.choice(ESTADOS, size=pedidos, p=_normalizar(PESO_ESTADO))

    customer_ids = [f"cli{i:08d}" for i in range(pedidos)]
    # Os primeiros pedidos sao de pessoas distintas; os restantes sao recompra
    # de uma pessoa sorteada entre elas. O sorteio usa um gerador derivado so
    # para isto, e assim o resto da base continua identico.
    #
    # A versao anterior fazia min(i, pessoas - 1), o que jogava todas as
    # recompras numa pessoa so: uma cliente com centenas de pedidos e recompra
    # medida de 0,01%, quando o parametro dizia 3%.
    sorteio = semente.derivar("recompra").numpy()
    unique_ids = [
        f"pes{i:08d}" if i < pessoas else f"pes{int(sorteio.integers(0, pessoas)):08d}"
        for i in range(pedidos)
    ]

    customers = pd.DataFrame(
        {
            "customer_id": customer_ids,
            "customer_unique_id": unique_ids,
            "customer_zip_code_prefix": [
                f"{rng.integers(1000, 99999):05d}" for _ in range(pedidos)
            ],
            "customer_city": ["cidade"] * pedidos,
            "customer_state": estados_das_pessoas,
        }
    )

    vendedores = max(pedidos // 30, 10)
    sellers = pd.DataFrame(
        {
            "seller_id": [f"ven{i:06d}" for i in range(vendedores)],
            "seller_zip_code_prefix": [
                f"{rng.integers(1000, 99999):05d}" for _ in range(vendedores)
            ],
            "seller_city": ["cidade"] * vendedores,
            "seller_state": rng.choice(ESTADOS, size=vendedores, p=_normalizar(PESO_ESTADO)),
        }
    )

    produtos = max(pedidos // 15, 20)
    products = pd.DataFrame(
        {
            "product_id": [f"pro{i:06d}" for i in range(produtos)],
            "product_category_name": rng.choice([*CATEGORIAS, None], size=produtos),
            "product_name_lenght": rng.integers(20, 60, size=produtos),
            "product_description_lenght": rng.integers(100, 2000, size=produtos),
            "product_photos_qty": rng.integers(1, 8, size=produtos),
            "product_weight_g": rng.integers(100, 20000, size=produtos),
            "product_length_cm": rng.integers(10, 100, size=produtos),
            "product_height_cm": rng.integers(2, 80, size=produtos),
            "product_width_cm": rng.integers(5, 90, size=produtos),
        }
    )

    translation = pd.DataFrame(
        {
            "product_category_name": list(CATEGORIAS),
            "product_category_name_english": [c.replace("_", " ") for c in CATEGORIAS],
        }
    )

    # Pedidos distribuidos ao longo de dois anos, como no dataset real.
    inicio = datetime(2017, 1, 1)
    minutos = rng.integers(0, 365 * 2 * 24 * 60, size=pedidos)
    compras = [inicio + timedelta(minutes=int(m)) for m in minutos]

    status = rng.choice(STATUS, size=pedidos, p=_normalizar(PESO_STATUS))
    dias_ate_entregar = rng.gamma(shape=4.0, scale=3.0, size=pedidos)
    # Na Olist o prazo prometido fica em torno de 24 dias e a entrega real em
    # torno de 12, por isso so cerca de 8% dos pedidos atrasam. Com a mesma
    # media nos dois, quase metade atrasava. A forma do sorteio nao muda, so o
    # centro e a dispersao, e o resto da base fica igual.
    folga_estimada = rng.normal(loc=24.0, scale=7.0, size=pedidos)

    entregues = status == "delivered"
    orders = pd.DataFrame(
        {
            "order_id": [f"ord{i:08d}" for i in range(pedidos)],
            "customer_id": customer_ids,
            "order_status": status,
            "order_purchase_timestamp": compras,
            "order_approved_at": [
                c + timedelta(hours=float(h))
                for c, h in zip(compras, rng.uniform(0.1, 24, pedidos), strict=True)
            ],
            "order_delivered_carrier_date": [
                c + timedelta(days=1) if e else None
                for c, e in zip(compras, entregues, strict=True)
            ],
            "order_delivered_customer_date": [
                c + timedelta(days=float(d)) if e else None
                for c, d, e in zip(compras, dias_ate_entregar, entregues, strict=True)
            ],
            "order_estimated_delivery_date": [
                c + timedelta(days=float(f)) for c, f in zip(compras, folga_estimada, strict=True)
            ],
        }
    )

    # Itens: um pedido pode ter mais de um.
    quantidades = rng.choice(ITENS_POR_PEDIDO, size=pedidos)
    linhas_de_item = []
    for indice, quantidade in enumerate(quantidades):
        for item in range(1, int(quantidade) + 1):
            linhas_de_item.append(
                (
                    f"ord{indice:08d}",
                    item,
                    f"pro{rng.integers(0, produtos):06d}",
                    f"ven{rng.integers(0, vendedores):06d}",
                    compras[indice] + timedelta(days=2),
                    round(float(rng.gamma(shape=2.0, scale=60.0)) + 10, 2),
                    round(float(rng.gamma(shape=2.0, scale=8.0)) + 5, 2),
                )
            )
    order_items = pd.DataFrame(
        linhas_de_item,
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

    valor_por_pedido = (
        order_items.groupby("order_id")["price"].sum()
        + order_items.groupby("order_id")["freight_value"].sum()
    )
    order_payments = pd.DataFrame(
        {
            "order_id": valor_por_pedido.index,
            "payment_sequential": 1,
            "payment_type": rng.choice(
                ("credit_card", "boleto", "voucher", "debit_card"),
                size=len(valor_por_pedido),
                p=_normalizar(PESO_PAGAMENTO),
            ),
            "payment_installments": rng.integers(1, 13, size=len(valor_por_pedido)),
            "payment_value": valor_por_pedido.to_numpy().round(2),
        }
    )

    pedidos_entregues = orders.loc[entregues, "order_id"]
    order_reviews = pd.DataFrame(
        {
            "review_id": [f"rev{i:08d}" for i in range(len(pedidos_entregues))],
            "order_id": pedidos_entregues.to_numpy(),
            "review_score": rng.choice(
                (1, 2, 3, 4, 5), size=len(pedidos_entregues), p=_normalizar(PESO_NOTA)
            ),
            "review_comment_title": None,
            "review_comment_message": None,
            "review_creation_date": orders.loc[
                entregues, "order_delivered_customer_date"
            ].to_numpy(),
            "review_answer_timestamp": orders.loc[
                entregues, "order_delivered_customer_date"
            ].to_numpy(),
        }
    )

    geolocation = pd.DataFrame(
        {
            "geolocation_zip_code_prefix": [f"{i:05d}" for i in range(1000, 1100)],
            "geolocation_lat": rng.uniform(-33, -5, size=100),
            "geolocation_lng": rng.uniform(-70, -35, size=100),
            "geolocation_city": ["cidade"] * 100,
            "geolocation_state": rng.choice(ESTADOS, size=100, p=_normalizar(PESO_ESTADO)),
        }
    )

    _log.info(
        "base em escala gerada",
        extra={"pedidos": pedidos, "itens": len(order_items)},
    )
    return BaseEmEscala(
        {
            "olist_customers": customers,
            "olist_sellers": sellers,
            "olist_products": products,
            "product_category_translation": translation,
            "olist_orders": orders,
            "olist_order_items": order_items,
            "olist_order_payments": order_payments,
            "olist_order_reviews": order_reviews,
            "olist_geolocation": geolocation,
        }
    )


def carregar_no_duckdb(conexao: duckdb.DuckDBPyConnection, base: BaseEmEscala) -> None:
    for nome, df in base.tabelas.items():
        # O nome vem das chaves fixas da base, não de entrada. A conferência é
        # defesa em profundidade: identificador fora do padrão nunca chega ao SQL.
        if not NOME_DE_TABELA.fullmatch(nome):
            raise ValueError(f"nome de tabela inválido: {nome!r}")
        conexao.register(f"_{nome}", df)
        conexao.execute(f"CREATE OR REPLACE TABLE {nome} AS SELECT * FROM _{nome}")  # nosec B608


def carregar_no_postgres(motor: Engine, base: BaseEmEscala) -> None:
    """Carrega no PostgreSQL respeitando a ordem das chaves estrangeiras.

    A ordem nao e detalhe: carregar pedido antes de cliente faz o banco
    recusar a carga inteira, e e justamente para isso que a chave existe.
    """
    ordem = (
        "olist_customers",
        "olist_sellers",
        "product_category_translation",
        "olist_products",
        "olist_orders",
        "olist_order_items",
        "olist_order_payments",
        "olist_order_reviews",
        "olist_geolocation",
    )
    with motor.begin() as conexao:
        for nome in ordem:
            base.tabelas[nome].to_sql(
                nome, conexao, if_exists="append", index=False, method="multi", chunksize=5_000
            )
    _log.info("base carregada no postgres", extra={"pedidos": base.total_de_pedidos})
