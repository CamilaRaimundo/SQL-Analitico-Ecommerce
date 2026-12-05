"""Regras dos arquivos T-SQL, conferidas sem precisar de SQL Server.

O teste que prova que as consultas funcionam é o de integração, contra o SQL
Server em contêiner. Este aqui pega antes, em qualquer máquina, o erro mais
comum de quem porta SQL do PostgreSQL: deixar para trás uma construção que o
SQL Server não conhece. Cada padrão proibido abaixo é uma diferença real
entre os dois dialetos.
"""

from __future__ import annotations

import re

import pytest

from sql_ecommerce.application.executor import (
    PASTA_TSQL_CONSULTAS,
    PASTA_TSQL_DDL,
    Consulta,
    comandos_de,
    listar,
)

TSQL = listar(PASTA_TSQL_CONSULTAS)
POSTGRES = listar()

# Construção do PostgreSQL que não existe, ou faz outra coisa, no SQL Server.
SO_DO_POSTGRES = {
    "cast com ::": r"::",
    "DATE_TRUNC com texto": r"DATE_TRUNC\s*\(",
    "EXTRACT": r"\bEXTRACT\s*\(",
    "AGE": r"\bAGE\s*\(",
    "GROUP BY por posição": r"GROUP BY\s+\d",
    "LIMIT": r"\bLIMIT\b",
    "ILIKE": r"\bILIKE\b",
    "booleano literal": r"\b(TRUE|FALSE)\b",
}


def _sem_comentario(sql: str) -> str:
    return "\n".join(linha.split("--", 1)[0] for linha in sql.splitlines())


def _colunas_do_select_final(sql: str) -> list[str]:
    """Apelidos (AS nome) do último SELECT, que é o que a consulta devolve."""
    corpo = _sem_comentario(sql)
    ultimo_select = corpo[corpo.rfind("\nSELECT") :]
    trecho = ultimo_select.split("\nFROM", 1)[0]
    return re.findall(r"\bAS\s+([a-z_][a-z0-9_]*)\s*(?:,|$)", trecho, flags=re.MULTILINE)


class TestMesmoConjunto:
    def test_sao_as_mesmas_25(self):
        assert [c.numero for c in TSQL] == list(range(1, 26))

    def test_cada_arquivo_tem_o_mesmo_nome_da_versao_postgres(self):
        assert [c.caminho.name for c in TSQL] == [c.caminho.name for c in POSTGRES]

    def test_a_pergunta_de_negocio_e_a_mesma(self):
        for tsql, pg in zip(TSQL, POSTGRES, strict=True):
            assert tsql.titulo == pg.titulo, tsql.nome

    def test_o_nivel_e_o_mesmo(self):
        for tsql, pg in zip(TSQL, POSTGRES, strict=True):
            assert tsql.nivel == pg.nivel, tsql.nome


@pytest.mark.parametrize("tsql", TSQL, ids=[f"{c.numero:02d}_{c.nome}" for c in TSQL])
class TestCadaConsultaTsql:
    def test_nao_sobrou_construcao_do_postgres(self, tsql: Consulta):
        corpo = _sem_comentario(tsql.sql)
        achados = [
            nome
            for nome, padrao in SO_DO_POSTGRES.items()
            if re.search(padrao, corpo, re.IGNORECASE)
        ]
        assert not achados, f"{tsql.caminho.name}: {achados}"

    def test_explica_o_que_mudou_do_postgres(self, tsql: Consulta):
        """Quem abre o arquivo precisa saber por que ele é diferente do outro."""
        assert "-- T-SQL" in tsql.sql, tsql.caminho.name

    def test_e_um_comando_so(self, tsql: Consulta):
        assert len(comandos_de(tsql.sql)) == 1, tsql.caminho.name

    def test_percentile_cont_so_como_janela(self, tsql: Consulta):
        """No SQL Server, PERCENTILE_CONT sem OVER é erro de sintaxe."""
        corpo = _sem_comentario(tsql.sql)
        for trecho in re.findall(
            r"PERCENTILE_CONT\([^;]*?\)\s*WITHIN GROUP\s*\([^)]*\)\s*\w*", corpo
        ):
            assert trecho.rstrip().endswith("OVER"), trecho

    def test_devolve_as_mesmas_colunas_da_versao_postgres(self, tsql: Consulta):
        pg = next(c for c in POSTGRES if c.numero == tsql.numero)
        colunas_tsql = _colunas_do_select_final(tsql.sql)
        colunas_pg = _colunas_do_select_final(pg.sql)
        # As consultas que usam CROSS APPLY devolvem a coluna calculada pelo
        # nome (f.faixa), sem AS. Basta que todo apelido do T-SQL exista no
        # PostgreSQL, na mesma ordem relativa.
        assert colunas_tsql == [c for c in colunas_pg if c in colunas_tsql], tsql.nome


class TestDdlTsql:
    @pytest.fixture(scope="class")
    def ddl(self) -> str:
        return (PASTA_TSQL_DDL / "01_esquema.sql").read_text(encoding="utf-8")

    def test_nao_usa_timestamp(self, ddl: str):
        """TIMESTAMP no SQL Server é ROWVERSION, não data."""
        assert not re.search(r"\bTIMESTAMP\b", _sem_comentario(ddl))

    def test_nao_usa_cascade(self, ddl: str):
        assert "CASCADE" not in _sem_comentario(ddl)

    def test_cria_as_nove_tabelas(self, ddl: str):
        criadas = re.findall(r"CREATE TABLE (\w+)", ddl)
        assert len(criadas) == 9

    def test_apaga_antes_quem_aponta(self, ddl: str):
        """Sem CASCADE, apagar olist_orders antes dos itens falha pela chave."""
        ordem = re.findall(r"DROP TABLE IF EXISTS (\w+)", ddl)
        assert ordem.index("olist_order_items") < ordem.index("olist_orders")
        assert ordem.index("olist_orders") < ordem.index("olist_customers")

    def test_as_mesmas_tabelas_do_postgres(self, ddl: str):
        from sql_ecommerce.application.executor import PASTA_DDL

        pg = (PASTA_DDL / "01_esquema.sql").read_text(encoding="utf-8")
        assert sorted(re.findall(r"CREATE TABLE (\w+)", ddl)) == sorted(
            re.findall(r"CREATE TABLE (\w+)", pg)
        )


def test_listar_pasta_vazia_explica(tmp_path):
    with pytest.raises(FileNotFoundError, match="nenhuma consulta"):
        listar(tmp_path)
