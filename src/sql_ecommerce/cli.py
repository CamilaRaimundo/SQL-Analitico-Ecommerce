"""Linha de comando do SQL Analítico.

sql-ecommerce listar                     mostra as 25 consultas com nivel e pergunta
sql-ecommerce rodar 12                   executa uma consulta e imprime o resultado
sql-ecommerce preparar --pedidos 50000   cria o esquema e carrega a base no PostgreSQL
sql-ecommerce medir                      roda EXPLAIN ANALYZE antes e depois dos indices
sql-ecommerce conferir                   roda as 25 e diz quais devolveram linha
"""

from __future__ import annotations

from typing import Annotated

import duckdb
import pandas as pd
import typer
from rich.console import Console
from rich.table import Table
from sqlalchemy import text

from shared.conexoes import banco_respondendo, motor_postgres
from shared.execucao import atual, medir
from shared.registro import configurar
from shared.semente import Semente
from sql_ecommerce.application.executor import (
    PASTA_DDL,
    PASTA_INDICES,
    PASTA_VIEWS,
    Consulta,
    comandos_de,
    listar,
    obter_consulta,
    rodar_no_duckdb,
    rodar_no_postgres,
)
from sql_ecommerce.infrastructure.fixture import carregar_no_duckdb

app = typer.Typer(
    help="25 consultas analíticas sobre o dataset público da Olist.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


@app.callback()
def principal(
    verboso: Annotated[bool, typer.Option("--verboso", "-v")] = False,
) -> None:
    configurar("DEBUG" if verboso else "INFO")


@app.command()
def listar_consultas() -> None:
    """Mostra as 25 consultas, com nível e pergunta de negócio."""
    tabela = Table(title="Consultas do SQL Analítico")
    tabela.add_column("#", justify="right")
    tabela.add_column("Nível")
    tabela.add_column("Pergunta")

    for consulta in listar():
        tabela.add_row(f"{consulta.numero:02d}", consulta.nivel, consulta.titulo[:70])
    console.print(tabela)


@app.command()
@medir("sql_ecommerce", "rodar")
def rodar(
    numero: Annotated[int, typer.Argument(help="Número da consulta, de 1 a 25")],
    postgres: Annotated[
        bool, typer.Option("--postgres", help="Roda no PostgreSQL em vez do DuckDB")
    ] = False,
    limite: Annotated[int, typer.Option(help="Quantas linhas mostrar")] = 20,
) -> None:
    """Executa uma consulta e imprime o resultado."""
    consulta = obter_consulta(numero)
    console.print(f"[bold]{consulta.titulo}[/bold]")
    console.print(f"[dim]nível: {consulta.nivel}[/dim]\n")

    if postgres:
        motor = motor_postgres()
        if not banco_respondendo(motor):
            console.print("[red]PostgreSQL não responde. Rode: docker compose up -d[/red]")
            raise typer.Exit(1)
        df = rodar_no_postgres(motor, consulta)
    else:
        conexao = duckdb.connect(":memory:")
        carregar_no_duckdb(conexao)
        df = rodar_no_duckdb(conexao, consulta)
        console.print("[dim]rodando na base de teste de 8 pedidos[/dim]\n")

    atual().contar("devolvidas", len(df))
    if df.empty:
        console.print("[yellow]nenhuma linha devolvida[/yellow]")
        return

    tabela = Table()
    for coluna in df.columns:
        tabela.add_column(coluna)
    for _, linha in df.head(limite).iterrows():
        tabela.add_row(*[str(valor) for valor in linha])
    console.print(tabela)
    if len(df) > limite:
        console.print(f"[dim]... e mais {len(df) - limite} linhas[/dim]")


@app.command()
def preparar(
    pedidos: Annotated[int, typer.Option(help="Tamanho da base")] = 50_000,
    semente: Annotated[int, typer.Option()] = 20261016,
) -> None:
    """Cria o esquema no PostgreSQL e carrega uma base no tamanho pedido."""
    from sql_ecommerce.infrastructure.base_em_escala import carregar_no_postgres, gerar

    motor = motor_postgres()
    if not banco_respondendo(motor):
        console.print("[red]PostgreSQL não responde. Rode: docker compose up -d[/red]")
        raise typer.Exit(1)

    console.print("criando o esquema...")
    with motor.begin() as conexao:
        for comando in comandos_de((PASTA_DDL / "01_esquema.sql").read_text(encoding="utf-8")):
            conexao.execute(text(comando))

    console.print(f"gerando {pedidos} pedidos...")
    base = gerar(pedidos, Semente(semente))
    carregar_no_postgres(motor, base)

    console.print("criando as views...")
    for caminho in sorted(PASTA_VIEWS.glob("*.sql")):
        with motor.begin() as conexao:
            for comando in comandos_de(caminho.read_text(encoding="utf-8")):
                conexao.execute(text(comando))

    console.print("criando os índices...")
    with motor.begin() as conexao:
        for comando in comandos_de((PASTA_INDICES / "01_indices.sql").read_text(encoding="utf-8")):
            conexao.execute(text(comando))

    console.print(
        f"[green]pronto: {base.total_de_pedidos} pedidos e {base.total_de_itens} itens[/green]"
    )


@app.command()
def conferir(
    postgres: Annotated[bool, typer.Option("--postgres")] = False,
) -> None:
    """Roda as 25 e mostra quantas linhas cada uma devolveu."""
    # Funcao nomeada e nao lambda: o lambda nao carrega anotacao de tipo, e
    # o mypy em modo estrito recusa chama-la.
    if postgres:
        motor = motor_postgres()
        if not banco_respondendo(motor):
            console.print("[red]PostgreSQL não responde.[/red]")
            raise typer.Exit(1)

        def executar(consulta: Consulta) -> pd.DataFrame:
            return rodar_no_postgres(motor, consulta)
    else:
        conexao = duckdb.connect(":memory:")
        carregar_no_duckdb(conexao)

        def executar(consulta: Consulta) -> pd.DataFrame:
            return rodar_no_duckdb(conexao, consulta)

    tabela = Table(title="Execução das 25 consultas")
    tabela.add_column("#", justify="right")
    tabela.add_column("Consulta")
    tabela.add_column("Linhas", justify="right")
    tabela.add_column("Colunas", justify="right")

    falhas = 0
    for consulta in listar():
        try:
            df = executar(consulta)
            tabela.add_row(
                f"{consulta.numero:02d}",
                consulta.nome.replace("_", " "),
                str(len(df)),
                str(len(df.columns)),
            )
        except Exception as erro:
            falhas += 1
            tabela.add_row(
                f"{consulta.numero:02d}", consulta.nome, "[red]erro[/red]", str(erro)[:40]
            )

    console.print(tabela)
    if falhas:
        console.print(f"[red]{falhas} consultas falharam[/red]")
        raise typer.Exit(1)
    console.print("[green]as 25 rodaram[/green]")


if __name__ == "__main__":
    app()
