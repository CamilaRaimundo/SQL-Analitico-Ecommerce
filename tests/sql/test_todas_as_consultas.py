"""Regras que valem para todas as 25 consultas.

O arquivo anterior confere o resultado de cada uma. Este confere propriedades
do conjunto: toda consulta roda, toda consulta devolve coluna com nome
legível, nenhuma consulta esquece de filtrar status, e assim por diante.

A parametrização vem do conftest: cada consulta vira um caso com nome
próprio, então quando uma falha o relatório diz qual.
"""

from __future__ import annotations

import re
from typing import ClassVar

import pandas as pd
import pytest

from sql_ecommerce.application.executor import (
    PASTA_CONSULTAS,
    listar,
    rodar_no_duckdb,
    traduzir_para_duckdb,
)


class TestEstruturaDoArquivo:
    def test_sao_exatamente_25(self):
        assert len(listar()) == 25

    def test_a_numeracao_vai_de_1_a_25_sem_buraco(self):
        numeros = [c.numero for c in listar()]
        assert numeros == list(range(1, 26))

    def test_nenhum_numero_repetido(self):
        numeros = [c.numero for c in listar()]
        assert len(numeros) == len(set(numeros))

    def test_o_nome_do_arquivo_segue_o_padrao(self):
        for caminho in PASTA_CONSULTAS.glob("*.sql"):
            assert re.match(r"^\d{2}_[a-z0-9_]+\.sql$", caminho.name), caminho.name

    def test_toda_consulta_abre_com_a_pergunta_de_negocio(self, consulta):
        """Consulta sem pergunta escrita é consulta que ninguém sabe para que
        serve seis meses depois."""
        primeira = consulta.sql.splitlines()[0]
        assert primeira.startswith("--")
        assert len(primeira) > 15

    def test_toda_consulta_declara_o_nivel(self, consulta):
        assert consulta.nivel != "nao declarado", consulta.nome

    @pytest.mark.parametrize(
        "nivel_valido",
        ["basico", "intermediario", "avancado"],
    )
    def test_os_niveis_sao_de_uma_lista_conhecida(self, nivel_valido):
        niveis = " ".join(c.nivel for c in listar())
        assert nivel_valido in niveis

    def test_tem_consulta_de_cada_nivel(self):
        niveis = [c.nivel for c in listar()]
        assert any("basico" in n for n in niveis)
        assert any("intermediario" in n for n in niveis)
        assert any("avancado" in n for n in niveis)

    def test_o_titulo_e_uma_pergunta_ou_afirmacao_util(self, consulta):
        assert len(consulta.titulo) > 10

    def test_toda_consulta_termina_com_ponto_e_virgula(self, consulta):
        assert consulta.sql.rstrip().endswith(";"), consulta.nome

    def test_nenhuma_consulta_usa_select_estrela_no_final(self, consulta):
        """SELECT * na saída final deixa o contrato da consulta implícito: se
        a tabela ganhar coluna, o relatório muda sozinho."""
        ultimo_select = consulta.sql.rstrip().rsplit("SELECT", 1)[-1]
        assert not re.match(r"\s*\*", ultimo_select), consulta.nome

    def test_nenhuma_consulta_tem_data_fixa_no_codigo(self, consulta):
        """Data cravada no SQL quebra quando a base é atualizada."""
        suspeitas = re.findall(r"'\d{4}-\d{2}-\d{2}'", consulta.sql)
        assert not suspeitas, f"{consulta.nome}: {suspeitas}"

    def test_nenhuma_consulta_usa_current_date(self, consulta):
        """CURRENT_DATE faz o resultado mudar a cada execução, e a base da
        Olist termina em 2018: tudo pareceria antigo. A consulta 14 tira a
        data de corte da própria base por causa disso, e cita CURRENT_DATE no
        comentário para explicar a escolha. Por isso o teste olha só o código,
        sem os comentários."""
        linhas_de_codigo = [
            linha for linha in consulta.sql.splitlines() if not linha.strip().startswith("--")
        ]
        codigo = " ".join(linhas_de_codigo)
        assert "CURRENT_DATE" not in codigo.upper(), consulta.nome


class TestExecucao:
    def test_toda_consulta_roda(self, consulta, conexao):
        rodar_no_duckdb(conexao, consulta)

    def test_toda_consulta_devolve_dataframe(self, consulta, conexao):
        assert isinstance(rodar_no_duckdb(conexao, consulta), pd.DataFrame)

    def test_toda_consulta_devolve_pelo_menos_uma_coluna(self, consulta, conexao):
        assert len(rodar_no_duckdb(conexao, consulta).columns) >= 1

    def test_nenhuma_coluna_sai_sem_nome(self, consulta, conexao):
        """Coluna chamada "?column?" significa expressão sem AS, e isso
        aparece feio no Power BI e quebra quem consome por nome."""
        colunas = rodar_no_duckdb(conexao, consulta).columns
        for coluna in colunas:
            assert not coluna.startswith("?"), f"{consulta.nome}: {coluna}"
            assert coluna.strip() != "", consulta.nome

    def test_os_nomes_de_coluna_estao_em_portugues_e_legiveis(self, consulta, conexao):
        """O relatório é lido por gente de negócio, não por quem escreveu."""
        for coluna in rodar_no_duckdb(conexao, consulta).columns:
            assert re.match(r"^[a-z][a-z0-9_]*$", coluna), f"{consulta.nome}: {coluna}"

    def test_rodar_duas_vezes_da_o_mesmo_resultado(self, consulta, conexao):
        """Consulta sem ORDER BY determinístico muda de ordem entre execuções
        e qualquer comparação vira loteria."""
        primeira = rodar_no_duckdb(conexao, consulta)
        segunda = rodar_no_duckdb(conexao, consulta)
        pd.testing.assert_frame_equal(primeira, segunda)


class TestFiltroDeStatus:
    """Pedido cancelado não é receita.

    A base tem ord-07 cancelado valendo 550 e ord-08 em processamento valendo
    66. Consulta de receita que esquecer o filtro infla o número, e é um erro
    que não dá erro.
    """

    CONSULTAS_DE_RECEITA: ClassVar[list[int]] = [1, 2, 4, 9, 10, 12, 16, 19, 21]

    @pytest.mark.parametrize("numero", CONSULTAS_DE_RECEITA)
    def test_consulta_de_receita_filtra_status(self, numero):
        from sql_ecommerce.application.executor import obter_consulta

        sql = obter_consulta(numero).sql
        assert "order_status" in sql, f"consulta {numero} não filtra status"

    @pytest.mark.parametrize("numero", [1, 4, 9, 19])
    def test_tirar_o_filtro_muda_o_resultado(self, numero, conexao):
        """Prova que o filtro está fazendo efeito, e não só presente.

        Procurar um valor específico na saída seria frágil: 500 aparece de
        forma legítima na consulta 19, onde pro-03 soma 200 mais 300. O que
        prova o ponto é comparar a soma com e sem o filtro: se as duas derem
        igual, o filtro não está filtrando nada.
        """
        from sql_ecommerce.application.executor import obter_consulta

        consulta = obter_consulta(numero)
        com_filtro = rodar_no_duckdb(conexao, consulta)

        sem_filtro_sql = consulta.sql.replace("o.order_status = 'delivered'", "1 = 1")
        sem_filtro = conexao.execute(sem_filtro_sql).fetchdf()

        colunas = [c for c in com_filtro.columns if "receita" in c or "valor" in c]
        assert colunas, f"consulta {numero} não tem coluna de valor"
        diferentes = [
            c
            for c in colunas
            if abs(float(com_filtro[c].sum()) - float(sem_filtro[c].sum())) > 0.01
        ]
        assert diferentes, (
            f"consulta {numero}: tirar o filtro de status não mudou nenhuma soma, "
            "o que significa que ele não está filtrando"
        )


class TestTraducaoParaDuckDb:
    def test_a_traducao_nao_mexe_no_que_ja_funciona(self):
        sql = "SELECT COUNT(*) FROM olist_orders;"
        assert traduzir_para_duckdb(sql) == sql

    def test_a_consulta_de_coorte_e_traduzida(self):
        from sql_ecommerce.application.executor import obter_consulta

        original = obter_consulta(13).sql
        traduzida = traduzir_para_duckdb(original)
        assert "AGE(" in original
        assert "AGE(" not in traduzida

    def test_a_consulta_de_rfm_e_traduzida(self):
        from sql_ecommerce.application.executor import obter_consulta

        traduzida = traduzir_para_duckdb(obter_consulta(14).sql)
        assert "date_diff" in traduzida

    def test_a_traducao_e_idempotente(self, consulta):
        """Traduzir duas vezes tem que dar o mesmo que traduzir uma."""
        uma = traduzir_para_duckdb(consulta.sql)
        assert traduzir_para_duckdb(uma) == uma

    def test_o_arquivo_no_disco_continua_postgresql(self, consulta):
        """A tradução acontece em memória. O arquivo é o que vai para o banco
        de verdade, e precisa continuar sendo PostgreSQL válido."""
        assert "date_diff" not in consulta.sql or consulta.numero == 0


class TestCoberturaDeConceitos:
    """O conjunto precisa exercitar o que as vagas pedem.

    Este teste existe para o dia em que alguém reescrever uma consulta e tirar
    sem querer o único exemplo de window function do projeto.
    """

    @pytest.mark.parametrize(
        ("conceito", "padrao"),
        [
            ("CTE", r"\bWITH\b"),
            ("window function", r"\bOVER\s*\("),
            ("PARTITION BY", r"\bPARTITION BY\b"),
            ("LAG", r"\bLAG\s*\("),
            ("ROW_NUMBER", r"\bROW_NUMBER\s*\("),
            ("RANK", r"\bRANK\s*\("),
            ("NTILE", r"\bNTILE\s*\("),
            ("soma acumulada", r"ROWS\s+(UNBOUNDED|BETWEEN)"),
            ("CASE", r"\bCASE\b"),
            ("HAVING", r"\bHAVING\b"),
            ("LEFT JOIN", r"\bLEFT JOIN\b"),
            ("anti-join", r"IS NULL"),
            ("CROSS JOIN", r"\bCROSS JOIN\b"),
            ("subconsulta", r"FROM\s*\(\s*SELECT"),
            ("DISTINCT", r"\bDISTINCT\b"),
            ("COALESCE", r"\bCOALESCE\s*\("),
            ("NULLIF", r"\bNULLIF\s*\("),
            ("percentil", r"PERCENTILE_CONT"),
            ("DATE_TRUNC", r"\bDATE_TRUNC\s*\("),
            ("EXTRACT", r"\bEXTRACT\s*\("),
            ("média móvel", r"PRECEDING"),
        ],
    )
    def test_o_conjunto_usa_o_conceito(self, conceito, padrao):
        tudo = "\n".join(c.sql for c in listar())
        assert re.search(padrao, tudo, re.IGNORECASE), f"nenhuma consulta usa {conceito}"
