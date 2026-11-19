"""As 25 consultas rodando no PostgreSQL de verdade.

Os testes de `tests/sql` rodam no DuckDB, que é rápido e dispensa container.
Mas as consultas foram escritas para PostgreSQL, e o DuckDB precisa de
tradução em dois pontos. Então testar só nele deixaria uma lacuna: o arquivo
que vai para o banco de produção nunca teria sido executado lá.

Estes testes fecham essa lacuna. Eles rodam o arquivo exatamente como está,
sem nenhuma tradução.

Precisa de um PostgreSQL na porta 55432. Com Docker: `docker compose up -d`.
Sem skip silencioso: quando o banco não está no ar, a mensagem diz o que
fazer.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from shared.conexoes import banco_respondendo, motor_postgres
from sql_ecommerce.application.executor import (
    PASTA_DDL,
    PASTA_INDICES,
    PASTA_VIEWS,
    comandos_de,
    rodar_no_postgres,
)
from sql_ecommerce.infrastructure.fixture import ESPERADO, montar

pytestmark = pytest.mark.integration


def _mesmo_valor(pg: object, dk: object) -> bool:
    """Compara valores vindos dos dois bancos.

    A comparação precisa de cuidado por causa de uma diferença real entre
    eles, que vale conhecer: o PostgreSQL devolve coluna NUMERIC como
    `Decimal('460.00')`, e o DuckDB devolve `float 460.0`. O valor é o mesmo,
    e `str()` nos dois dá resultado diferente.

    Isso não afeta o Power BI, que lê o tipo do banco, mas afeta quem consome
    em Python e compara texto. Comparar número como número resolve.
    """
    import math
    from decimal import Decimal

    if pg is None and dk is None:
        return True
    if pg is None or dk is None:
        # NaN do pandas no lugar de None é equivalente aqui.
        for valor in (pg, dk):
            if isinstance(valor, float) and math.isnan(valor):
                continue
            if valor is not None:
                return False
        return True

    numericos = (int, float, Decimal)
    if isinstance(pg, numericos) and isinstance(dk, numericos):
        if isinstance(pg, float) and math.isnan(pg):
            return isinstance(dk, float) and math.isnan(dk)
        return float(pg) == pytest.approx(float(dk), rel=1e-6)

    # Segunda diferença de tipo entre os bancos: `DATE_TRUNC(...)::DATE`
    # devolve `datetime.date` no PostgreSQL e `Timestamp` no DuckDB. O valor
    # é o mesmo dia; só a precisão declarada muda.
    import datetime as dt

    import pandas as pd

    if isinstance(pg, (dt.date, dt.datetime, pd.Timestamp)) and isinstance(
        dk, (dt.date, dt.datetime, pd.Timestamp)
    ):
        return pd.Timestamp(pg).normalize() == pd.Timestamp(dk).normalize()

    return str(pg) == str(dk)


@pytest.fixture(scope="module")
def motor():
    motor = motor_postgres()
    if not banco_respondendo(motor):
        pytest.skip("PostgreSQL não responde na porta 55432. Suba com: docker compose up -d")
    return motor


@pytest.fixture(scope="module")
def banco_preparado(motor):
    """Cria o esquema, carrega a base de teste e cria as views.

    Usa a base pequena, e não a de 50 mil: aqui o objetivo é conferir
    resultado contra valor conhecido, não medir desempenho.
    """
    ddl = (PASTA_DDL / "01_esquema.sql").read_text(encoding="utf-8")
    with motor.begin() as conexao:
        for comando in comandos_de(ddl):
            conexao.execute(text(comando))

    base = montar()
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
    tabelas = base.como_dicionario()
    with motor.begin() as conexao:
        for nome in ordem:
            tabelas[nome].to_sql(nome, conexao, if_exists="append", index=False)

    for caminho in sorted(PASTA_VIEWS.glob("*.sql")):
        with motor.begin() as conexao:
            for comando in comandos_de(caminho.read_text(encoding="utf-8")):
                conexao.execute(text(comando))

    return motor


class TestEsquema:
    def test_as_nove_tabelas_existem(self, banco_preparado):
        with banco_preparado.connect() as conexao:
            nomes = {
                linha[0]
                for linha in conexao.execute(
                    text(
                        "SELECT table_name FROM information_schema.tables "
                        "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
                    )
                )
            }
        esperadas = {
            "olist_customers",
            "olist_sellers",
            "olist_products",
            "product_category_translation",
            "olist_orders",
            "olist_order_items",
            "olist_order_payments",
            "olist_order_reviews",
            "olist_geolocation",
        }
        assert esperadas <= nomes

    def test_a_chave_estrangeira_esta_declarada(self, banco_preparado):
        """Sem ela, um JOIN errado devolve número plausível e ninguém percebe."""
        with banco_preparado.connect() as conexao:
            total = conexao.execute(
                text(
                    "SELECT COUNT(*) FROM information_schema.table_constraints "
                    "WHERE constraint_type = 'FOREIGN KEY' AND table_schema = 'public'"
                )
            ).scalar_one()
        assert int(total) >= 6

    def test_a_chave_recusa_pedido_de_cliente_que_nao_existe(self, banco_preparado):
        """A prova de que a chave está fazendo efeito, e não só declarada."""
        from sqlalchemy.exc import IntegrityError

        with pytest.raises(IntegrityError), banco_preparado.begin() as conexao:
            conexao.execute(
                text(
                    "INSERT INTO olist_orders (order_id, customer_id, order_status) "
                    "VALUES ('ord-fantasma', 'cli-que-nao-existe', 'delivered')"
                )
            )

    def test_a_restricao_de_nota_recusa_valor_fora_da_faixa(self, banco_preparado):
        from sqlalchemy.exc import IntegrityError

        with pytest.raises(IntegrityError), banco_preparado.begin() as conexao:
            conexao.execute(
                text(
                    "INSERT INTO olist_order_reviews (review_id, order_id, review_score) "
                    "VALUES ('rev-x', 'ord-01', 9)"
                )
            )

    def test_as_tres_views_existem(self, banco_preparado):
        with banco_preparado.connect() as conexao:
            nomes = {
                linha[0]
                for linha in conexao.execute(
                    text(
                        "SELECT table_name FROM information_schema.views WHERE table_schema = 'public'"
                    )
                )
            }
        assert {"vw_pedido_consolidado", "vw_receita_mensal", "vw_cliente"} <= nomes


class TestAsVinteECincoNoPostgres:
    """O arquivo roda como está, sem nenhuma tradução."""

    def test_toda_consulta_roda_no_postgres(self, consulta, banco_preparado):
        rodar_no_postgres(banco_preparado, consulta)

    def test_toda_consulta_devolve_as_mesmas_colunas_do_duckdb(
        self, consulta, banco_preparado, conexao
    ):
        """Se o PostgreSQL e o DuckDB devolverem colunas diferentes, a
        tradução mudou mais do que devia."""
        from sql_ecommerce.application.executor import rodar_no_duckdb

        do_postgres = rodar_no_postgres(banco_preparado, consulta)
        do_duckdb = rodar_no_duckdb(conexao, consulta)
        assert list(do_postgres.columns) == list(do_duckdb.columns), consulta.nome


class TestResultadosIguaisNosDoisBancos:
    """O mesmo número nos dois bancos.

    Este é o teste que prova que a tradução para DuckDB não mudou o
    resultado. Sem ele, os 491 testes rápidos poderiam estar validando um
    comportamento que não existe no banco de verdade.
    """

    @pytest.mark.parametrize("numero", [1, 2, 3, 4, 7, 9, 10, 12, 18, 25])
    def test_o_resultado_bate(self, numero, banco_preparado, conexao):
        from sql_ecommerce.application.executor import obter_consulta, rodar_no_duckdb

        consulta = obter_consulta(numero)
        do_postgres = rodar_no_postgres(banco_preparado, consulta)
        do_duckdb = rodar_no_duckdb(conexao, consulta)

        assert len(do_postgres) == len(do_duckdb), f"consulta {numero}: linhas diferentes"

        for coluna in do_postgres.columns:
            valores_pg = do_postgres[coluna].tolist()
            valores_dk = do_duckdb[coluna].tolist()
            for pg, dk in zip(valores_pg, valores_dk, strict=True):
                assert _mesmo_valor(pg, dk), (
                    f"consulta {numero}, coluna {coluna}: "
                    f"postgres={pg!r} ({type(pg).__name__}), "
                    f"duckdb={dk!r} ({type(dk).__name__})"
                )


class TestValoresConhecidosNoPostgres:
    """Os mesmos valores calculados à mão, agora no banco de verdade."""

    def test_receita_total(self, banco_preparado):
        from sql_ecommerce.application.executor import obter_consulta

        df = rodar_no_postgres(banco_preparado, obter_consulta(1))
        assert float(df["receita_total"].sum()) == pytest.approx(ESPERADO["receita_total"])

    def test_ticket_medio(self, banco_preparado):
        from sql_ecommerce.application.executor import obter_consulta

        df = rodar_no_postgres(banco_preparado, obter_consulta(2))
        assert float(df["ticket_medio"].iloc[0]) == pytest.approx(ESPERADO["ticket_medio"])

    def test_taxa_de_recompra(self, banco_preparado):
        from sql_ecommerce.application.executor import obter_consulta

        df = rodar_no_postgres(banco_preparado, obter_consulta(12))
        assert float(df["taxa_de_recompra"].iloc[0]) == pytest.approx(ESPERADO["taxa_de_recompra"])

    def test_o_fan_out_infla_na_mesma_proporcao(self, banco_preparado):
        from sql_ecommerce.application.executor import obter_consulta

        df = rodar_no_postgres(banco_preparado, obter_consulta(18))
        assert float(df["percentual_de_inflacao"].iloc[0]) == pytest.approx(19.82, abs=0.01)


class TestViews:
    def test_a_view_de_pedido_tem_uma_linha_por_pedido(self, banco_preparado):
        """O ponto da view: nenhuma multiplicação."""
        with banco_preparado.connect() as conexao:
            linhas = conexao.execute(
                text("SELECT COUNT(*) FROM vw_pedido_consolidado")
            ).scalar_one()
            pedidos = conexao.execute(text("SELECT COUNT(*) FROM olist_orders")).scalar_one()
        assert int(linhas) == int(pedidos) == ESPERADO["pedidos_totais"]

    def test_a_view_nao_infla_a_receita(self, banco_preparado):
        """A view resolve o fan-out: a soma dela bate com a forma correta."""
        with banco_preparado.connect() as conexao:
            total = conexao.execute(
                text(
                    "SELECT SUM(valor_total) FROM vw_pedido_consolidado WHERE status = 'delivered'"
                )
            ).scalar_one()
        assert float(total) == pytest.approx(ESPERADO["receita_total"])

    def test_a_view_de_cliente_agrupa_por_pessoa(self, banco_preparado):
        with banco_preparado.connect() as conexao:
            pessoas = conexao.execute(text("SELECT COUNT(*) FROM vw_cliente")).scalar_one()
        assert int(pessoas) == ESPERADO["pessoas_distintas"]

    def test_a_view_mensal_soma_o_mesmo_total(self, banco_preparado):
        with banco_preparado.connect() as conexao:
            total = conexao.execute(
                text("SELECT SUM(receita_total) FROM vw_receita_mensal")
            ).scalar_one()
        assert float(total) == pytest.approx(ESPERADO["receita_total"])

    def test_a_view_marca_o_pedido_atrasado(self, banco_preparado):
        with banco_preparado.connect() as conexao:
            atrasados = conexao.execute(
                text("SELECT COUNT(*) FROM vw_pedido_consolidado WHERE atrasou IS TRUE")
            ).scalar_one()
        assert int(atrasados) == 1  # só ord-03


class TestIndices:
    @pytest.fixture(scope="class")
    def com_indices(self, banco_preparado):
        sql = (PASTA_INDICES / "01_indices.sql").read_text(encoding="utf-8")
        with banco_preparado.begin() as conexao:
            for comando in comandos_de(sql):
                conexao.execute(text(comando))
        return banco_preparado

    def test_os_indices_foram_criados(self, com_indices):
        with com_indices.connect() as conexao:
            nomes = {
                linha[0]
                for linha in conexao.execute(
                    text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")
                )
            }
        esperados = {
            "ix_orders_entregues",
            "ix_orders_customer",
            "ix_customers_unique",
            "ix_customers_estado",
            "ix_items_product",
            "ix_items_seller",
            "ix_orders_mes",
            "ix_products_categoria",
            "ix_reviews_score",
        }
        assert esperados <= nomes

    def test_o_indice_parcial_e_mesmo_parcial(self, com_indices):
        """Índice na coluna inteira seria inútil: 97% dos pedidos são
        delivered, então ele não separaria nada."""
        with com_indices.connect() as conexao:
            definicao = conexao.execute(
                text("SELECT indexdef FROM pg_indexes WHERE indexname = 'ix_orders_entregues'")
            ).scalar_one()
        assert "WHERE" in str(definicao)
        assert "delivered" in str(definicao)

    def test_o_indice_de_mes_e_sobre_expressao(self, com_indices):
        with com_indices.connect() as conexao:
            definicao = conexao.execute(
                text("SELECT indexdef FROM pg_indexes WHERE indexname = 'ix_orders_mes'")
            ).scalar_one()
        assert "date_trunc" in str(definicao).lower()

    def test_as_consultas_continuam_dando_o_mesmo_resultado(self, com_indices):
        """Índice não pode mudar resultado. Se mudar, algo está muito errado."""
        from sql_ecommerce.application.executor import obter_consulta

        df = rodar_no_postgres(com_indices, obter_consulta(1))
        assert float(df["receita_total"].sum()) == pytest.approx(ESPERADO["receita_total"])


class TestExplain:
    def test_o_explain_devolve_plano(self, banco_preparado):
        from sql_ecommerce.application.executor import obter_consulta
        from sql_ecommerce.application.otimizacao import medir

        medicao = medir(banco_preparado, obter_consulta(1), repeticoes=2)
        assert len(medicao.plano) > 50
        assert medicao.mediana_em_ms > 0

    def test_o_plano_diz_se_houve_varredura_ou_indice(self, banco_preparado):
        from sql_ecommerce.application.executor import obter_consulta
        from sql_ecommerce.application.otimizacao import medir

        medicao = medir(banco_preparado, obter_consulta(1), repeticoes=2)
        assert medicao.faz_varredura_completa or medicao.usa_indice
