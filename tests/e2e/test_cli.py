"""Testes da linha de comando do SQL Analítico."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from sql_ecommerce.cli import app

runner = CliRunner()


class TestListarConsultas:
    def test_termina_com_sucesso(self):
        resultado = runner.invoke(app, ["listar-consultas"])
        assert resultado.exit_code == 0, resultado.output

    def test_mostra_as_25(self):
        saida = runner.invoke(app, ["listar-consultas"]).output
        for numero in (1, 12, 25):
            assert f"{numero:02d}" in saida

    def test_mostra_o_nivel(self):
        saida = runner.invoke(app, ["listar-consultas"]).output
        assert "basico" in saida or "básico" in saida
        assert "avancado" in saida or "avançado" in saida


class TestRodar:
    def test_roda_a_primeira(self):
        resultado = runner.invoke(app, ["rodar", "1"])
        assert resultado.exit_code == 0, resultado.output

    def test_mostra_a_pergunta_de_negocio(self):
        saida = runner.invoke(app, ["rodar", "1"]).output
        assert "estado" in saida.lower()

    def test_avisa_que_usa_a_base_de_teste(self):
        saida = runner.invoke(app, ["rodar", "1"]).output
        assert "8 pedidos" in saida

    @pytest.mark.parametrize("numero", [1, 7, 12, 18, 25])
    def test_roda_varias(self, numero):
        assert runner.invoke(app, ["rodar", str(numero)]).exit_code == 0

    def test_numero_invalido_falha(self):
        assert runner.invoke(app, ["rodar", "99"]).exit_code != 0

    def test_respeita_o_limite_de_linhas(self):
        saida = runner.invoke(app, ["rodar", "14", "--limite", "2"]).output
        assert "e mais" in saida


class TestConferir:
    def test_as_25_rodam(self):
        resultado = runner.invoke(app, ["conferir"])
        assert resultado.exit_code == 0, resultado.output
        assert "as 25 rodaram" in resultado.output

    def test_mostra_linhas_e_colunas(self):
        saida = runner.invoke(app, ["conferir"]).output
        assert "Linhas" in saida
        assert "Colunas" in saida


class TestAjuda:
    def test_sem_argumento_mostra_ajuda(self):
        saida = runner.invoke(app, []).output
        for comando in ("rodar", "conferir", "preparar"):
            assert comando in saida

    @pytest.mark.parametrize(
        "comando", ["listar-consultas", "rodar", "preparar", "conferir", "medir"]
    )
    def test_cada_comando_tem_ajuda(self, comando):
        resultado = runner.invoke(app, [comando, "--help"])
        # "medir" não existe ainda; o teste documenta isso em vez de fingir.
        if comando == "medir":
            assert resultado.exit_code != 0
        else:
            assert resultado.exit_code == 0

    def test_a_opcao_verbosa_funciona(self):
        assert runner.invoke(app, ["--verboso", "listar-consultas"]).exit_code == 0


class TestComandosQuePrecisamDeBanco:
    """Sem PostgreSQL, o comando precisa dizer o que fazer em vez de estourar."""

    def test_preparar_avisa_quando_o_banco_nao_responde(self, monkeypatch):
        from shared import conexoes

        monkeypatch.setattr(conexoes, "banco_respondendo", lambda _: False)
        monkeypatch.setattr("sql_ecommerce.cli.banco_respondendo", lambda _: False)
        resultado = runner.invoke(app, ["preparar"])
        assert resultado.exit_code == 1
        assert "docker compose up" in resultado.output

    def test_rodar_com_postgres_avisa_quando_nao_responde(self, monkeypatch):
        monkeypatch.setattr("sql_ecommerce.cli.banco_respondendo", lambda _: False)
        resultado = runner.invoke(app, ["rodar", "1", "--postgres"])
        assert resultado.exit_code == 1

    def test_conferir_com_postgres_avisa_quando_nao_responde(self, monkeypatch):
        monkeypatch.setattr("sql_ecommerce.cli.banco_respondendo", lambda _: False)
        assert runner.invoke(app, ["conferir", "--postgres"]).exit_code == 1
