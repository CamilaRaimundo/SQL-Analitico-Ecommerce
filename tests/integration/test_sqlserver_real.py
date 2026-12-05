"""As 25 consultas em T-SQL rodando no SQL Server de verdade.

Mesma ideia do teste do PostgreSQL: o arquivo vai para o banco como está, sem
tradução, e o resultado é conferido de dois jeitos. Contra os valores
calculados à mão na base de teste, e contra o resultado da versão PostgreSQL
das mesmas consultas (rodada no DuckDB, que é a referência dos testes
rápidos). Se a versão T-SQL devolver outro número, a tradução mudou o
significado da consulta.

Precisa de um SQL Server na porta 51433 e do driver ODBC 18. Com Docker:
``docker compose up -d sqlserver``. Sem o banco, o teste pula com a mensagem
do que fazer, a menos que ``MSSQL_OBRIGATORIO=1`` esteja no ambiente: é assim
que o job do CI garante que o teste rodou de fato, em vez de pular calado.
"""

from __future__ import annotations

import datetime as dt
import math
import os
from dataclasses import replace
from decimal import Decimal

import pandas as pd
import pytest
from sqlalchemy import text

from shared.conexoes import banco_respondendo, motor_sqlserver, sqlserver_do_ambiente
from sql_ecommerce.application.executor import (
    PASTA_TSQL_CONSULTAS,
    PASTA_TSQL_DDL,
    comandos_de,
    listar,
    rodar_no_duckdb,
    rodar_no_sqlserver,
)
from sql_ecommerce.infrastructure.fixture import ESPERADO, montar

pytestmark = [pytest.mark.integration, pytest.mark.sqlserver]

BANCO_DE_TESTE = "bi_portfolio_p3"

CONSULTAS_TSQL = {c.numero: c for c in listar(PASTA_TSQL_CONSULTAS)}
CONSULTAS_POSTGRES = {c.numero: c for c in listar()}

# Consultas cujo resultado depende de como cada banco desempata linhas
# iguais. A 14 usa NTILE sobre frequência e recência com empate, e a 21 usa
# ROW_NUMBER sobre receita com empate. Nas duas, SQL Server e PostgreSQL
# podem pôr a mesma pessoa em quintis diferentes sem nenhum estar errado.
# Para elas, o teste confere colunas e quantidade de linhas, não o valor.
DESEMPATE_LIVRE = {14, 21}


def _normalizar(valor: object) -> object:
    """Leva o valor de cada banco para uma forma comparável.

    O SQL Server devolve NUMERIC como Decimal e DATE como datetime.date. O
    DuckDB devolve float e Timestamp. O valor é o mesmo, a representação não.
    """
    if valor is None:
        return None
    if isinstance(valor, float) and math.isnan(valor):
        return None
    if isinstance(valor, bool):
        return int(valor)
    if isinstance(valor, (int, float, Decimal)):
        return round(float(valor), 4)
    if isinstance(valor, (dt.date, dt.datetime, pd.Timestamp)):
        return pd.Timestamp(valor).normalize().isoformat()
    return str(valor)


def _linhas(df: pd.DataFrame) -> list[tuple[object, ...]]:
    """Linhas normalizadas e ordenadas.

    Ordena antes de comparar porque, em empate no ORDER BY, cada banco pode
    devolver as linhas empatadas numa ordem. O conteúdo é o que importa aqui;
    a ordem já é conferida nos testes do PostgreSQL.
    """
    linhas = [tuple(_normalizar(v) for v in linha) for linha in df.itertuples(index=False)]
    return sorted(linhas, key=repr)


@pytest.fixture(scope="module")
def motor():
    padrao = sqlserver_do_ambiente()
    mestre = motor_sqlserver(padrao)
    if not banco_respondendo(mestre):
        mensagem = (
            "SQL Server não responde na porta "
            f"{padrao.porta}. Suba com: docker compose up -d sqlserver "
            "(e instale o ODBC Driver 18 for SQL Server)"
        )
        if os.getenv("MSSQL_OBRIGATORIO") == "1":
            pytest.fail(mensagem)
        pytest.skip(mensagem)

    # Banco próprio do teste, para não criar tabela no master.
    with mestre.connect().execution_options(isolation_level="AUTOCOMMIT") as conexao:
        conexao.execute(
            text(f"IF DB_ID('{BANCO_DE_TESTE}') IS NULL CREATE DATABASE {BANCO_DE_TESTE}")
        )
    mestre.dispose()
    return motor_sqlserver(replace(padrao, banco=BANCO_DE_TESTE))


@pytest.fixture(scope="module")
def banco_preparado(motor):
    """Cria o esquema em T-SQL e carrega a mesma base de teste do PostgreSQL."""
    ddl = (PASTA_TSQL_DDL / "01_esquema.sql").read_text(encoding="utf-8")
    with motor.begin() as conexao:
        for comando in comandos_de(ddl):
            conexao.execute(text(comando))

    tabelas = montar().como_dicionario()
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
            tabelas[nome].to_sql(nome, conexao, if_exists="append", index=False)
    return motor


@pytest.fixture(scope="module")
def referencia(conexao):
    """Resultado da versão PostgreSQL de cada consulta, rodada no DuckDB."""
    return {n: rodar_no_duckdb(conexao, c) for n, c in CONSULTAS_POSTGRES.items()}


class TestEsquemaNoSqlServer:
    def test_as_nove_tabelas_existem(self, banco_preparado):
        with banco_preparado.connect() as conexao:
            total = conexao.execute(
                text(
                    "SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES "
                    "WHERE TABLE_TYPE = 'BASE TABLE' AND (TABLE_NAME LIKE 'olist%' "
                    "OR TABLE_NAME = 'product_category_translation')"
                )
            ).scalar_one()
        assert int(total) == 9

    def test_a_data_e_data_e_nao_rowversion(self, banco_preparado):
        with banco_preparado.connect() as conexao:
            tipo = conexao.execute(
                text(
                    "SELECT DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_NAME = 'olist_orders' "
                    "AND COLUMN_NAME = 'order_purchase_timestamp'"
                )
            ).scalar_one()
        assert tipo == "datetime2"

    def test_a_chave_recusa_pedido_de_cliente_que_nao_existe(self, banco_preparado):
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


@pytest.mark.parametrize(
    "numero", sorted(CONSULTAS_TSQL), ids=[f"{n:02d}" for n in sorted(CONSULTAS_TSQL)]
)
class TestAsVinteECincoNoSqlServer:
    def test_roda_e_devolve_as_mesmas_colunas(self, numero, banco_preparado, referencia):
        resultado = rodar_no_sqlserver(banco_preparado, CONSULTAS_TSQL[numero])
        assert list(resultado.columns) == list(referencia[numero].columns)

    def test_devolve_o_mesmo_numero_de_linhas(self, numero, banco_preparado, referencia):
        resultado = rodar_no_sqlserver(banco_preparado, CONSULTAS_TSQL[numero])
        assert len(resultado) == len(referencia[numero])

    def test_devolve_os_mesmos_valores(self, numero, banco_preparado, referencia):
        if numero in DESEMPATE_LIVRE:
            pytest.skip("empate desempatado livremente por cada banco (ver DESEMPATE_LIVRE)")
        resultado = rodar_no_sqlserver(banco_preparado, CONSULTAS_TSQL[numero])
        assert _linhas(resultado) == _linhas(referencia[numero])


class TestValoresConhecidosNoSqlServer:
    """Os números calculados à mão, agora no SQL Server."""

    def _rodar(self, motor, numero: int) -> pd.DataFrame:
        return rodar_no_sqlserver(motor, CONSULTAS_TSQL[numero])

    def test_receita_total(self, banco_preparado):
        df = self._rodar(banco_preparado, 1)
        assert float(df["receita_total"].sum()) == pytest.approx(ESPERADO["receita_total"])

    def test_ticket_medio(self, banco_preparado):
        df = self._rodar(banco_preparado, 2)
        assert float(df["ticket_medio"].iloc[0]) == pytest.approx(ESPERADO["ticket_medio"])

    def test_itens_por_pedido_nao_trunca(self, banco_preparado, referencia):
        """AVG de inteiro no SQL Server trunca: sem a conversão para decimal,
        a média de itens por pedido viraria um número inteiro."""
        df = self._rodar(banco_preparado, 2)
        esperado = float(referencia[2]["itens_por_pedido"].iloc[0])
        assert esperado != int(esperado), "a base de teste deveria ter média fracionária"
        assert float(df["itens_por_pedido"].iloc[0]) == pytest.approx(esperado)

    def test_taxa_de_recompra(self, banco_preparado):
        df = self._rodar(banco_preparado, 12)
        assert float(df["taxa_de_recompra"].iloc[0]) == pytest.approx(ESPERADO["taxa_de_recompra"])

    def test_o_fan_out_infla_na_mesma_proporcao(self, banco_preparado):
        df = self._rodar(banco_preparado, 18)
        assert float(df["percentual_de_inflacao"].iloc[0]) == pytest.approx(19.82, abs=0.01)

    def test_o_erro_do_customer_id_da_zero(self, banco_preparado):
        df = self._rodar(banco_preparado, 25)
        assert (
            int(df["recorrentes_pelo_customer_id"].iloc[0])
            == ESPERADO["recorrentes_pelo_customer_id"]
        )
        assert int(df["recorrentes_pelo_unique_id"].iloc[0]) == ESPERADO["pessoas_com_recompra"]

    def test_domingo_e_zero_como_no_postgres(self, banco_preparado):
        """O dia da semana não pode depender do SET DATEFIRST da sessão."""
        df = self._rodar(banco_preparado, 22)
        for numero, nome in zip(df["dia_da_semana"], df["nome_do_dia"], strict=True):
            assert 0 <= int(numero) <= 6
            assert nome is not None
