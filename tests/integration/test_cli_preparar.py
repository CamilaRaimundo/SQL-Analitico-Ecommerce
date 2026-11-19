"""Testes do comando que monta o banco do zero.

Em arquivo separado de proposito. O comando `preparar` apaga e recria o
esquema inteiro, entao rodar junto com os testes de medicao deixava o
resultado dependente da ordem de execucao: as vezes passava, as vezes nao.

Teste que depende de ordem e pior que teste que falha, porque da para culpar
o acaso e seguir em frente. Aqui a fixture monta o estado que estes testes
precisam e nao compartilha nada com os outros arquivos.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text
from typer.testing import CliRunner

from shared.conexoes import banco_respondendo, motor_postgres
from sql_ecommerce.cli import app

pytestmark = pytest.mark.integration

runner = CliRunner()


@pytest.fixture(scope="module")
def motor():
    motor = motor_postgres()
    if not banco_respondendo(motor):
        pytest.skip("PostgreSQL nao responde na porta 55432. Rode: docker compose up -d")
    return motor


class TestComandoPreparar:
    """O comando que monta o banco do zero."""

    def test_prepara_o_banco_inteiro(self, motor):
        resultado = runner.invoke(app, ["preparar", "--pedidos", "500"])
        assert resultado.exit_code == 0, resultado.output
        assert "pronto" in resultado.output

    def test_depois_de_preparar_as_consultas_rodam(self, motor):
        runner.invoke(app, ["preparar", "--pedidos", "500"])
        resultado = runner.invoke(app, ["conferir", "--postgres"])
        assert resultado.exit_code == 0, resultado.output
        assert "as 25 rodaram" in resultado.output

    def test_rodar_uma_consulta_no_postgres(self, motor):
        resultado = runner.invoke(app, ["rodar", "1", "--postgres"])
        assert resultado.exit_code == 0, resultado.output
        assert "SP" in resultado.output

    def test_a_semente_deixa_a_preparacao_reproduzivel(self, motor):
        runner.invoke(app, ["preparar", "--pedidos", "300", "--semente", "77"])
        with motor.connect() as conexao:
            primeiro = conexao.execute(
                text("SELECT SUM(price) FROM olist_order_items")
            ).scalar_one()

        runner.invoke(app, ["preparar", "--pedidos", "300", "--semente", "77"])
        with motor.connect() as conexao:
            segundo = conexao.execute(text("SELECT SUM(price) FROM olist_order_items")).scalar_one()

        assert float(primeiro) == pytest.approx(float(segundo))
