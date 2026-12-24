"""Executa as consultas do diretorio sql/consultas.

As consultas sao escritas em PostgreSQL, que e o banco citado nas vagas. Os
testes rapidos rodam no DuckDB, que nao precisa de container.

Os dois dialetos sao quase iguais, mas nao totalmente, e esse "quase" e o que
quebra na pratica. As diferencas tratadas aqui estao todas documentadas na
funcao de traducao, uma a uma. Nada e traduzido por adivinhacao: se aparecer
construcao que o DuckDB nao entende e que nao esta na lista, o teste falha e
alguem precisa decidir o que fazer, em vez de o resultado sair silenciosamente
diferente.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

from shared.registro import obter

if TYPE_CHECKING:
    import duckdb
    from sqlalchemy import Engine

_log = obter("sql_ecommerce.executor")

RAIZ = Path(__file__).resolve().parents[3]


def _pasta_sql() -> Path:
    """Onde estao os arquivos .sql.

    No repositorio do SQL Analítico, ficam em sql/ na raiz. Instalado como dependencia
    (o Analytics Engineering usa a base de teste daqui), o pacote leva uma copia em
    sql_ecommerce/sql, porque a raiz do repositorio nao vem junto.
    """
    empacotada = Path(__file__).resolve().parents[1] / "sql"
    return empacotada if empacotada.is_dir() else RAIZ / "sql"


PASTA_SQL = _pasta_sql()
PASTA_CONSULTAS = PASTA_SQL / "consultas"
PASTA_VIEWS = PASTA_SQL / "views"
PASTA_INDICES = PASTA_SQL / "indices"
PASTA_DDL = PASTA_SQL / "ddl"

# As mesmas 25 consultas e o mesmo esquema em T-SQL, para o SQL Server. Ficam
# numa pasta separada, e nao traduzidas na hora como no DuckDB, porque e o
# arquivo .sql que vai para o banco de producao, e ele precisa poder ser
# aberto, lido e executado como esta.
PASTA_TSQL = PASTA_SQL / "tsql"
PASTA_TSQL_CONSULTAS = PASTA_TSQL / "consultas"
PASTA_TSQL_DDL = PASTA_TSQL / "ddl"


@dataclass(frozen=True)
class Consulta:
    """Uma consulta lida do disco."""

    numero: int
    nome: str
    caminho: Path
    sql: str

    @property
    def titulo(self) -> str:
        """Primeira linha de comentario, que descreve a pergunta de negocio."""
        for linha in self.sql.splitlines():
            if linha.startswith("--") and linha.strip() != "--":
                return linha.lstrip("- ").strip()
        return self.nome

    @property
    def nivel(self) -> str:
        """Nivel declarado no cabecalho da consulta."""
        achado = re.search(r"-- Nivel: ([^.\n]+)", self.sql)
        return achado.group(1).strip() if achado else "nao declarado"


def listar(pasta: Path = PASTA_CONSULTAS) -> list[Consulta]:
    """Todas as consultas, em ordem numerica.

    A ordem vem do nome do arquivo, que comeca com dois digitos. Ordenar por
    nome funciona ate 99 consultas e dispensa um indice separado que alguem
    esqueceria de atualizar.

    Por padrao le as consultas em PostgreSQL. Com ``PASTA_TSQL_CONSULTAS``, le
    as mesmas 25 escritas em T-SQL.
    """
    consultas: list[Consulta] = []
    for caminho in sorted(pasta.glob("*.sql")):
        numero = int(caminho.stem.split("_")[0])
        nome = caminho.stem.split("_", 1)[1]
        consultas.append(Consulta(numero, nome, caminho, caminho.read_text(encoding="utf-8")))
    if not consultas:
        raise FileNotFoundError(f"nenhuma consulta em {pasta}")
    return consultas


def obter_consulta(numero: int) -> Consulta:
    for consulta in listar():
        if consulta.numero == numero:
            return consulta
    disponiveis = ", ".join(str(c.numero) for c in listar())
    raise KeyError(f"consulta {numero} não existe. Há: {disponiveis}")


def traduzir_para_duckdb(sql: str) -> str:
    """Ajusta o que o DuckDB escreve diferente do PostgreSQL.

    Cada substituicao abaixo corresponde a uma diferenca real encontrada ao
    rodar as consultas nos dois bancos. Elas estao aqui e nao espalhadas nas
    consultas porque o arquivo .sql precisa continuar sendo PostgreSQL valido:
    e ele que vai para o banco de verdade.
    """
    traduzido = sql

    # AGE(a, b) nao existe no DuckDB como funcao de dois argumentos devolvendo
    # intervalo compativel com EXTRACT(YEAR ...). A conta de meses entre duas
    # datas vira aritmetica direta sobre ano e mes.
    traduzido = re.sub(
        r"\(EXTRACT\(YEAR FROM AGE\((\w+\.\w+), (\w+\.\w+)\)\) \* 12\s*"
        r"\+ EXTRACT\(MONTH FROM AGE\(\1, \2\)\)\)::INT",
        r"((EXTRACT(YEAR FROM \1) - EXTRACT(YEAR FROM \2)) * 12 "
        r"+ (EXTRACT(MONTH FROM \1) - EXTRACT(MONTH FROM \2)))::INT",
        traduzido,
    )

    # EXTRACT(EPOCH FROM intervalo) devolve segundos nos dois, mas o DuckDB
    # exige date_diff para intervalo entre TIMESTAMP em algumas versoes. A
    # forma abaixo funciona nos dois.
    traduzido = traduzido.replace(
        "EXTRACT(EPOCH FROM (r.data_de_corte - b.ultima_compra))::INT / 86400",
        "CAST(date_diff('day', b.ultima_compra, r.data_de_corte) AS INT)",
    )

    # O DuckDB aceita PERCENTILE_CONT como agregacao direta; a sintaxe
    # WITHIN GROUP tambem funciona, entao nada a fazer aqui. Mantido o
    # comentario para quem procurar.

    return traduzido


def rodar_no_duckdb(conexao: duckdb.DuckDBPyConnection, consulta: Consulta) -> pd.DataFrame:
    """Executa uma consulta no DuckDB e devolve o resultado."""
    sql = traduzir_para_duckdb(consulta.sql)
    try:
        return conexao.execute(sql).fetchdf()
    except Exception as erro:
        raise RuntimeError(
            f"consulta {consulta.numero:02d} ({consulta.nome}) falhou no DuckDB: {erro}"
        ) from erro


def rodar_no_postgres(motor: Engine, consulta: Consulta) -> pd.DataFrame:
    """Executa a consulta no PostgreSQL, sem nenhuma traducao.

    Este e o teste que importa: o arquivo .sql roda como esta, no banco para o
    qual foi escrito.
    """
    return rodar_no_motor(motor, consulta)


def rodar_no_sqlserver(motor: Engine, consulta: Consulta) -> pd.DataFrame:
    """Executa a versao T-SQL da consulta no SQL Server, sem traducao."""
    return rodar_no_motor(motor, consulta)


def rodar_no_motor(motor: Engine, consulta: Consulta) -> pd.DataFrame:
    """Executa o arquivo como esta, em qualquer banco com motor SQLAlchemy."""
    from sqlalchemy import text

    with motor.connect() as conexao:
        resultado = conexao.execute(text(consulta.sql))
        return pd.DataFrame(resultado.fetchall(), columns=list(resultado.keys()))


def rodar_todas_no_duckdb(
    conexao: duckdb.DuckDBPyConnection,
) -> dict[int, pd.DataFrame]:
    """Roda as 25 e devolve um dicionario por numero."""
    resultados: dict[int, pd.DataFrame] = {}
    for consulta in listar():
        resultados[consulta.numero] = rodar_no_duckdb(conexao, consulta)
    _log.info("consultas executadas", extra={"quantidade": len(resultados)})
    return resultados


def ler_script(pasta: Path, nome: str) -> str:
    caminho = pasta / nome
    if not caminho.exists():
        raise FileNotFoundError(f"{caminho} não existe")
    return caminho.read_text(encoding="utf-8")


def comandos_de(sql: str) -> list[str]:
    """Separa um script em comandos.

    Divide no ponto e virgula e descarta o que sobrou em branco ou so com
    comentario. Suficiente para os scripts deste projeto, que nao tem funcao
    nem bloco com ponto e virgula interno.
    """
    comandos = []
    for bruto in sql.split(";"):
        limpo = "\n".join(
            linha for linha in bruto.splitlines() if not linha.strip().startswith("--")
        ).strip()
        if limpo:
            comandos.append(limpo)
    return comandos
