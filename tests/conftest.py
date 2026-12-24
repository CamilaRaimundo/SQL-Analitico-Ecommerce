"""Fixtures do SQL Analítico.

A base de teste é pequena e montada em memória, então gerar uma vez por
sessão deixa a suíte em poucos segundos mesmo rodando 25 consultas várias
vezes cada.
"""

from __future__ import annotations

from collections.abc import Iterator

import duckdb
import pytest
from hypothesis import HealthCheck, settings

from sql_ecommerce.application.executor import Consulta, listar, rodar_no_duckdb
from sql_ecommerce.infrastructure.fixture import BaseDeTeste, carregar_no_duckdb

settings.register_profile(
    "portfolio",
    deadline=None,
    max_examples=100,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
    print_blob=True,
)
settings.load_profile("portfolio")


@pytest.fixture(scope="session")
def conexao() -> Iterator[duckdb.DuckDBPyConnection]:
    """DuckDB em memória com as nove tabelas carregadas."""
    con = duckdb.connect(":memory:")
    carregar_no_duckdb(con)
    yield con
    con.close()


@pytest.fixture(scope="session")
def base() -> BaseDeTeste:
    from sql_ecommerce.infrastructure.fixture import montar

    return montar()


@pytest.fixture(scope="session")
def consultas() -> list[Consulta]:
    return listar()


@pytest.fixture(scope="session")
def resultados(conexao: duckdb.DuckDBPyConnection, consultas: list[Consulta]):
    """Resultado de todas as 25, para os testes que olham o conjunto."""
    return {c.numero: rodar_no_duckdb(conexao, c) for c in consultas}


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    """Parametriza por consulta quando o teste pede o argumento `consulta`.

    Isso faz cada uma das 25 virar um caso de teste com nome próprio na
    saída, em vez de um laço dentro de um teste só. Quando uma falha, o
    relatório diz qual.
    """
    if "consulta" in metafunc.fixturenames:
        todas = listar()
        metafunc.parametrize(
            "consulta",
            todas,
            ids=[f"{c.numero:02d}_{c.nome}" for c in todas],
        )
