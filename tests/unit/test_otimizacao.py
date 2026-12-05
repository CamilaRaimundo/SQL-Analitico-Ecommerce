"""Testes das classes de medição.

A medição em si precisa de PostgreSQL e está em tests/integration. Aqui ficam
as contas de ganho e a leitura do plano, que são lógica pura e precisam estar
certas: um sinal trocado aqui transformaria perda em ganho no documento.
"""

from __future__ import annotations

import pytest

from sql_ecommerce.application.otimizacao import Comparacao, Medicao

PLANO_COM_INDICE = """Index Scan using ix_orders_customer on olist_orders
  Index Cond: (customer_id = 'cli00024999'::text)
  Planning Time: 0.123 ms
  Execution Time: 0.456 ms"""

PLANO_COM_VARREDURA = """Seq Scan on olist_orders  (cost=0.00..1234.00 rows=50000)
  Filter: (order_status = 'delivered'::text)
  Planning Time: 0.089 ms
  Execution Time: 123.456 ms"""

PLANO_BITMAP = """Bitmap Heap Scan on olist_order_items
  Recheck Cond: (product_id = 'pro001500'::text)
  ->  Bitmap Index Scan on ix_items_product"""


class TestMedicao:
    def test_mediana_de_tempos(self):
        medicao = Medicao(1, "x", [10.0, 20.0, 30.0], "")
        assert medicao.mediana_em_ms == 20.0

    def test_mediana_com_quantidade_par(self):
        medicao = Medicao(1, "x", [10.0, 20.0, 30.0, 40.0], "")
        assert medicao.mediana_em_ms == 25.0

    def test_menor_tempo(self):
        assert Medicao(1, "x", [10.0, 5.0, 30.0], "").menor_em_ms == 5.0

    def test_uma_medida_so(self):
        medicao = Medicao(1, "x", [42.0], "")
        assert medicao.mediana_em_ms == medicao.menor_em_ms == 42.0

    def test_reconhece_index_scan(self):
        assert Medicao(1, "x", [1.0], PLANO_COM_INDICE).usa_indice is True

    def test_reconhece_bitmap_index_scan(self):
        assert Medicao(1, "x", [1.0], PLANO_BITMAP).usa_indice is True

    def test_reconhece_index_only_scan(self):
        plano = "Index Only Scan using ix_customers_unique on olist_customers"
        assert Medicao(1, "x", [1.0], plano).usa_indice is True

    def test_varredura_nao_e_indice(self):
        assert Medicao(1, "x", [1.0], PLANO_COM_VARREDURA).usa_indice is False

    def test_reconhece_varredura_completa(self):
        assert Medicao(1, "x", [1.0], PLANO_COM_VARREDURA).faz_varredura_completa is True

    def test_plano_com_indice_nao_e_varredura(self):
        assert Medicao(1, "x", [1.0], PLANO_COM_INDICE).faz_varredura_completa is False

    def test_a_palavra_index_solta_nao_basta(self):
        """Procurar só "Index" daria falso positivo: a palavra aparece em
        outras partes do plano."""
        plano = "Seq Scan on t  (Rows Removed by Index Recheck: 0)"
        assert Medicao(1, "x", [1.0], plano).usa_indice is False


class TestComparacao:
    def test_ganho_de_metade_do_tempo(self):
        antes = Medicao(1, "x", [100.0], "")
        depois = Medicao(1, "x", [50.0], "")
        assert Comparacao(antes, depois).ganho_percentual == pytest.approx(50.0)

    def test_ganho_de_noventa_por_cento(self):
        comparacao = Comparacao(Medicao(1, "x", [100.0], ""), Medicao(1, "x", [10.0], ""))
        assert comparacao.ganho_percentual == pytest.approx(90.0)
        assert comparacao.vezes_mais_rapido == pytest.approx(10.0)

    def test_perda_da_ganho_negativo(self):
        """Índice pode atrasar consulta que lê a tabela inteira, e o
        documento precisa registrar isso em vez de esconder."""
        comparacao = Comparacao(Medicao(1, "x", [100.0], ""), Medicao(1, "x", [120.0], ""))
        assert comparacao.ganho_percentual == pytest.approx(-20.0)
        assert comparacao.vezes_mais_rapido < 1.0

    def test_sem_mudanca_da_zero(self):
        comparacao = Comparacao(Medicao(1, "x", [100.0], ""), Medicao(1, "x", [100.0], ""))
        assert comparacao.ganho_percentual == pytest.approx(0.0)
        assert comparacao.vezes_mais_rapido == pytest.approx(1.0)

    def test_tempo_zero_antes_nao_divide_por_zero(self):
        comparacao = Comparacao(Medicao(1, "x", [0.0], ""), Medicao(1, "x", [10.0], ""))
        assert comparacao.ganho_percentual == 0.0

    def test_tempo_zero_depois_nao_divide_por_zero(self):
        comparacao = Comparacao(Medicao(1, "x", [10.0], ""), Medicao(1, "x", [0.0], ""))
        assert comparacao.vezes_mais_rapido == 1.0

    def test_detecta_mudanca_de_plano(self):
        comparacao = Comparacao(
            Medicao(1, "x", [100.0], PLANO_COM_VARREDURA),
            Medicao(1, "x", [10.0], PLANO_COM_INDICE),
        )
        assert comparacao.mudou_de_plano is True

    def test_plano_igual_nao_mudou(self):
        comparacao = Comparacao(
            Medicao(1, "x", [100.0], PLANO_COM_VARREDURA),
            Medicao(1, "x", [98.0], PLANO_COM_VARREDURA),
        )
        assert comparacao.mudou_de_plano is False

    @pytest.mark.parametrize(
        ("antes", "depois", "ganho_esperado"),
        [
            (200.0, 100.0, 50.0),
            (100.0, 25.0, 75.0),
            (1000.0, 1.0, 99.9),
            (10.0, 15.0, -50.0),
            (5.0, 5.0, 0.0),
        ],
    )
    def test_varios_casos_de_ganho(self, antes, depois, ganho_esperado):
        comparacao = Comparacao(Medicao(1, "x", [antes], ""), Medicao(1, "x", [depois], ""))
        assert comparacao.ganho_percentual == pytest.approx(ganho_esperado, abs=0.1)


class TestRemoverIndices:
    def test_extrai_os_nomes_do_proprio_script(self):
        """Manter uma segunda lista de nomes é convite para desatualizar."""
        import re

        from sql_ecommerce.application.executor import PASTA_INDICES

        sql = (PASTA_INDICES / "01_indices.sql").read_text(encoding="utf-8")
        nomes = re.findall(r"CREATE INDEX IF NOT EXISTS (\w+)", sql)
        assert len(nomes) == 9
        assert "ix_orders_entregues" in nomes


class TestDefesaDoMedidor:
    """O medidor monta SQL com texto porque EXPLAIN e DDL não aceitam
    parâmetro. Estes testes provam que só passa o formato permitido."""

    def test_so_aceita_um_comando_de_leitura(self):
        import pytest

        from sql_ecommerce.application.otimizacao import ComandoRecusado, _so_leitura

        assert _so_leitura("  SELECT 1;  ") == "SELECT 1"
        assert _so_leitura("with x as (select 1) select * from x").startswith("with")
        for perigoso in ("DELETE FROM pedidos", "SELECT 1; DROP TABLE pedidos", "drop table x"):
            with pytest.raises(ComandoRecusado):
                _so_leitura(perigoso)

    def test_aceita_a_consulta_do_catalogo_que_abre_com_comentario(self):
        from sql_ecommerce.application.executor import listar
        from sql_ecommerce.application.otimizacao import _so_leitura

        for consulta in listar():
            assert _so_leitura(consulta.sql).upper().startswith(("SELECT", "WITH"))

    def test_comentario_nao_esconde_comando_perigoso(self):
        import pytest

        from sql_ecommerce.application.otimizacao import ComandoRecusado, _so_leitura

        assert _so_leitura("-- pergunta; com ponto e virgula\nSELECT 1") == "SELECT 1"
        assert _so_leitura("SELECT '--x' AS y") == "SELECT '--x' AS y"
        for perigoso in (
            "-- so comentario\nDELETE FROM t",
            "SELECT 1 /* */; DROP TABLE t",
        ):
            with pytest.raises(ComandoRecusado):
                _so_leitura(perigoso)

    def test_nome_de_indice_fora_do_padrao_e_recusado(self):
        import pytest
        from sqlalchemy import create_engine

        from sql_ecommerce.application.otimizacao import ComandoRecusado, remover_indices

        motor = create_engine("sqlite://")
        with pytest.raises(ComandoRecusado):
            remover_indices(motor, "CREATE INDEX IF NOT EXISTS Idx_Maiusculo ON t (c);")
