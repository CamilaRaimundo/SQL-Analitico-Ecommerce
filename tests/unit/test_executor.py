"""Testes do executor e da tradução entre dialetos.

A tradução é a parte do projeto que mais pode enganar: se ela mudar algo além
do necessário, os testes rápidos passam a validar um comportamento que não
existe no PostgreSQL. Por isso ela é testada sozinha, e não só pelo resultado.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from sql_ecommerce.application.executor import (
    PASTA_CONSULTAS,
    Consulta,
    comandos_de,
    ler_script,
    listar,
    obter_consulta,
    traduzir_para_duckdb,
)


class TestListar:
    def test_devolve_as_25(self):
        assert len(listar()) == 25

    def test_em_ordem_numerica(self):
        numeros = [c.numero for c in listar()]
        assert numeros == sorted(numeros)

    def test_o_numero_vem_do_nome_do_arquivo(self):
        primeira = listar()[0]
        assert primeira.numero == 1
        assert primeira.caminho.name.startswith("01_")

    def test_o_nome_tira_o_prefixo_numerico(self):
        assert listar()[0].nome == "receita_por_estado"

    def test_o_sql_e_lido_do_disco(self):
        primeira = listar()[0]
        assert primeira.sql == primeira.caminho.read_text(encoding="utf-8")


class TestObterConsulta:
    @pytest.mark.parametrize("numero", range(1, 26))
    def test_encontra_cada_uma(self, numero):
        assert obter_consulta(numero).numero == numero

    def test_numero_inexistente_levanta_erro_util(self):
        with pytest.raises(KeyError, match="não existe"):
            obter_consulta(99)

    def test_a_mensagem_lista_os_disponiveis(self):
        with pytest.raises(KeyError, match="1, 2, 3"):
            obter_consulta(99)


class TestTitulo:
    def test_pega_a_primeira_linha_de_comentario(self):
        consulta = Consulta(1, "teste", Path("x"), "-- 01. Pergunta?\nSELECT 1;")
        assert consulta.titulo == "01. Pergunta?"

    def test_pula_linha_de_comentario_vazia(self):
        consulta = Consulta(1, "teste", Path("x"), "--\n-- Pergunta real\nSELECT 1;")
        assert consulta.titulo == "Pergunta real"

    def test_sem_comentario_usa_o_nome(self):
        assert Consulta(1, "sem_comentario", Path("x"), "SELECT 1;").titulo == "sem_comentario"

    def test_toda_consulta_real_tem_titulo(self, consulta):
        assert consulta.titulo != consulta.nome
        assert len(consulta.titulo) > 10


class TestNivel:
    def test_le_o_nivel_declarado(self):
        consulta = Consulta(1, "x", Path("x"), "-- t\n--\n-- Nivel: avancado. Window.\nSELECT 1;")
        assert consulta.nivel == "avancado"

    def test_sem_nivel_declarado(self):
        assert Consulta(1, "x", Path("x"), "-- t\nSELECT 1;").nivel == "nao declarado"


class TestTraducao:
    def test_sql_simples_nao_muda(self):
        sql = "SELECT COUNT(*) FROM olist_orders;"
        assert traduzir_para_duckdb(sql) == sql

    def test_tira_o_age_da_consulta_de_coorte(self):
        traduzida = traduzir_para_duckdb(obter_consulta(13).sql)
        assert "AGE(" not in traduzida

    def test_mantem_o_sentido_da_conta_de_meses(self):
        """A tradução precisa continuar calculando meses entre duas datas."""
        traduzida = traduzir_para_duckdb(obter_consulta(13).sql)
        assert "* 12" in traduzida
        assert "EXTRACT(YEAR" in traduzida
        assert "EXTRACT(MONTH" in traduzida

    def test_traduz_a_recencia_do_rfm(self):
        traduzida = traduzir_para_duckdb(obter_consulta(14).sql)
        assert "date_diff" in traduzida

    def test_e_idempotente(self, consulta):
        uma = traduzir_para_duckdb(consulta.sql)
        assert traduzir_para_duckdb(uma) == uma

    def test_nao_muda_o_tamanho_demais(self, consulta):
        """A tradução deve ser cirúrgica. Se mudar muito, está mexendo em
        coisa que não devia."""
        original = len(consulta.sql)
        traduzida = len(traduzir_para_duckdb(consulta.sql))
        assert abs(traduzida - original) < original * 0.15, consulta.nome

    def test_nao_mexe_nos_comentarios(self, consulta):
        """Comentário traduzido indicaria regex solta demais."""
        comentarios_originais = [
            linha for linha in consulta.sql.splitlines() if linha.strip().startswith("--")
        ]
        comentarios_traduzidos = [
            linha
            for linha in traduzir_para_duckdb(consulta.sql).splitlines()
            if linha.strip().startswith("--")
        ]
        assert comentarios_originais == comentarios_traduzidos


class TestComandosDe:
    def test_separa_no_ponto_e_virgula(self):
        assert len(comandos_de("SELECT 1; SELECT 2;")) == 2

    def test_descarta_vazio(self):
        assert len(comandos_de("SELECT 1;;;")) == 1

    def test_descarta_comentario_solto(self):
        assert comandos_de("-- so comentario\n;SELECT 1;") == ["SELECT 1"]

    def test_tira_comentario_de_dentro_do_comando(self):
        resultado = comandos_de("-- explica\nCREATE TABLE t (a INT);")
        assert resultado == ["CREATE TABLE t (a INT)"]

    def test_script_vazio(self):
        assert comandos_de("") == []

    def test_script_so_com_comentario(self):
        assert comandos_de("-- nada aqui\n-- nem aqui\n") == []

    def test_o_ddl_real_tem_varios_comandos(self):
        from sql_ecommerce.application.executor import PASTA_DDL

        comandos = comandos_de((PASTA_DDL / "01_esquema.sql").read_text(encoding="utf-8"))
        criacoes = [c for c in comandos if c.upper().startswith("CREATE TABLE")]
        assert len(criacoes) == 9

    def test_o_script_de_indices_tem_create_e_analyze(self):
        from sql_ecommerce.application.executor import PASTA_INDICES

        comandos = comandos_de((PASTA_INDICES / "01_indices.sql").read_text(encoding="utf-8"))
        assert sum(1 for c in comandos if c.upper().startswith("CREATE INDEX")) == 9
        assert sum(1 for c in comandos if c.upper().startswith("ANALYZE")) == 7


class TestLerScript:
    def test_le_o_ddl(self):
        from sql_ecommerce.application.executor import PASTA_DDL

        assert "CREATE TABLE" in ler_script(PASTA_DDL, "01_esquema.sql")

    def test_arquivo_inexistente_levanta_erro(self):
        with pytest.raises(FileNotFoundError, match="não existe"):
            ler_script(PASTA_CONSULTAS, "99_nao_existe.sql")
