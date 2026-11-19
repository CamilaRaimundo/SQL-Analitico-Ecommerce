"""Testes do gerador de base grande.

A base de 50 mil pedidos é o que torna a seção de otimização possível. Se ela
gerar dado com proporção errada, a medição fica sobre uma base que não se
parece com nada, e a conclusão não vale.
"""

from __future__ import annotations

import pytest

from shared.semente import Semente
from sql_ecommerce.infrastructure.base_em_escala import (
    CATEGORIAS,
    ESTADOS,
    FRACAO_ENTREGUE,
    PESO_ESTADO,
    PESO_NOTA,
    PESO_PAGAMENTO,
    PESO_STATUS,
    _normalizar,
    gerar,
)


class TestNormalizar:
    def test_soma_um(self):
        assert sum(_normalizar((1.0, 2.0, 3.0))) == pytest.approx(1.0)

    def test_mantem_a_proporcao(self):
        normalizado = _normalizar((1.0, 3.0))
        assert normalizado[1] / normalizado[0] == pytest.approx(3.0)

    def test_lista_que_ja_soma_um_nao_muda(self):
        assert _normalizar((0.5, 0.5)) == pytest.approx([0.5, 0.5])

    def test_peso_unico(self):
        assert _normalizar((7.0,)) == pytest.approx([1.0])

    def test_soma_zero_levanta_erro(self):
        with pytest.raises(ValueError, match="precisa ser positivo"):
            _normalizar((0.0, 0.0))

    def test_soma_negativa_levanta_erro(self):
        with pytest.raises(ValueError, match="precisa ser positivo"):
            _normalizar((-1.0, -2.0))

    @pytest.mark.parametrize(
        ("nome", "pesos"),
        [
            ("estado", PESO_ESTADO),
            ("status", PESO_STATUS),
            ("nota", PESO_NOTA),
            ("pagamento", PESO_PAGAMENTO),
        ],
    )
    def test_todos_os_pesos_do_projeto_normalizam(self, nome, pesos):
        assert sum(_normalizar(pesos)) == pytest.approx(1.0), nome

    def test_a_quantidade_de_pesos_bate_com_a_de_opcoes(self):
        assert len(PESO_ESTADO) == len(ESTADOS)
        assert len(PESO_NOTA) == 5


class TestGerar:
    @pytest.fixture(scope="class")
    @staticmethod
    def base():
        """Base pequena: 2 mil pedidos bastam para checar proporção."""
        return gerar(2_000, Semente(42))

    def test_gera_a_quantidade_pedida(self, base):
        assert base.total_de_pedidos == 2_000

    def test_gera_mais_itens_que_pedidos(self, base):
        """Um pedido pode ter até três itens."""
        assert base.total_de_itens > base.total_de_pedidos

    def test_as_nove_tabelas_vem_preenchidas(self, base):
        assert len(base.tabelas) == 9
        for nome, df in base.tabelas.items():
            assert len(df) > 0, nome

    def test_a_proporcao_de_entregues_bate(self, base):
        pedidos = base.tabelas["olist_orders"]
        fracao = (pedidos["order_status"] == "delivered").mean()
        assert fracao == pytest.approx(FRACAO_ENTREGUE, abs=0.02)

    def test_sao_paulo_concentra_os_pedidos(self, base):
        """42% no dataset real. Com 2 mil pedidos a margem é maior."""
        clientes = base.tabelas["olist_customers"]
        fracao_sp = (clientes["customer_state"] == "SP").mean()
        assert fracao_sp == pytest.approx(0.447, abs=0.05)

    def test_a_nota_5_e_a_mais_comum(self, base):
        notas = base.tabelas["olist_order_reviews"]["review_score"]
        assert notas.mode().iloc[0] == 5

    def test_o_cartao_e_a_forma_mais_usada(self, base):
        formas = base.tabelas["olist_order_payments"]["payment_type"]
        assert formas.mode().iloc[0] == "credit_card"

    def test_as_categorias_sao_as_declaradas(self, base):
        presentes = set(base.tabelas["olist_products"]["product_category_name"].dropna())
        assert presentes <= set(CATEGORIAS)

    def test_tem_produto_sem_categoria(self, base):
        assert base.tabelas["olist_products"]["product_category_name"].isna().any()

    def test_so_pedido_entregue_tem_data_de_entrega(self, base):
        pedidos = base.tabelas["olist_orders"]
        nao_entregues = pedidos[pedidos["order_status"] != "delivered"]
        assert nao_entregues["order_delivered_customer_date"].isna().all()

    def test_todo_entregue_tem_data_de_entrega(self, base):
        pedidos = base.tabelas["olist_orders"]
        entregues = pedidos[pedidos["order_status"] == "delivered"]
        assert entregues["order_delivered_customer_date"].notna().all()

    def test_a_entrega_vem_depois_da_compra(self, base):
        pedidos = base.tabelas["olist_orders"]
        entregues = pedidos[pedidos["order_status"] == "delivered"]
        assert (
            entregues["order_delivered_customer_date"] > entregues["order_purchase_timestamp"]
        ).all()

    def test_os_pedidos_cobrem_dois_anos(self, base):
        datas = base.tabelas["olist_orders"]["order_purchase_timestamp"]
        intervalo = max(datas) - min(datas)
        assert 600 < intervalo.days <= 730

    def test_so_pedido_entregue_tem_avaliacao(self, base):
        pedidos = base.tabelas["olist_orders"]
        entregues = set(pedidos[pedidos["order_status"] == "delivered"]["order_id"])
        avaliados = set(base.tabelas["olist_order_reviews"]["order_id"])
        assert avaliados <= entregues

    def test_o_valor_do_pagamento_bate_com_o_dos_itens(self, base):
        """Pagamento gerado a partir da soma dos itens: tem que fechar."""
        itens = base.tabelas["olist_order_items"]
        por_pedido = (itens["price"] + itens["freight_value"]).groupby(itens["order_id"]).sum()
        pagamentos = base.tabelas["olist_order_payments"].set_index("order_id")["payment_value"]
        comum = por_pedido.index.intersection(pagamentos.index)
        assert len(comum) > 0
        diferenca = (por_pedido[comum] - pagamentos[comum]).abs().max()
        assert float(diferenca) < 0.02

    def test_preco_sempre_positivo(self, base):
        assert (base.tabelas["olist_order_items"]["price"] > 0).all()

    def test_frete_sempre_positivo(self, base):
        assert (base.tabelas["olist_order_items"]["freight_value"] > 0).all()


class TestIntegridadeEmEscala:
    @pytest.fixture(scope="class")
    @staticmethod
    def base():
        return gerar(1_000, Semente(7))

    def test_todo_pedido_tem_cliente(self, base):
        clientes = set(base.tabelas["olist_customers"]["customer_id"])
        assert set(base.tabelas["olist_orders"]["customer_id"]) <= clientes

    def test_todo_item_tem_pedido(self, base):
        pedidos = set(base.tabelas["olist_orders"]["order_id"])
        assert set(base.tabelas["olist_order_items"]["order_id"]) <= pedidos

    def test_todo_item_tem_produto_e_vendedor(self, base):
        produtos = set(base.tabelas["olist_products"]["product_id"])
        vendedores = set(base.tabelas["olist_sellers"]["seller_id"])
        itens = base.tabelas["olist_order_items"]
        assert set(itens["product_id"]) <= produtos
        assert set(itens["seller_id"]) <= vendedores

    def test_a_chave_do_item_e_unica(self, base):
        itens = base.tabelas["olist_order_items"]
        assert not itens.duplicated(subset=["order_id", "order_item_id"]).any()

    def test_o_id_do_pedido_e_unico(self, base):
        assert base.tabelas["olist_orders"]["order_id"].is_unique


class TestReprodutibilidade:
    def test_a_mesma_semente_gera_a_mesma_base(self):
        import pandas as pd

        primeira = gerar(500, Semente(99))
        segunda = gerar(500, Semente(99))
        for nome in primeira.tabelas:
            pd.testing.assert_frame_equal(
                primeira.tabelas[nome], segunda.tabelas[nome], check_like=False
            )

    def test_sementes_diferentes_geram_bases_diferentes(self):
        primeira = gerar(500, Semente(1))
        segunda = gerar(500, Semente(2))
        assert not primeira.tabelas["olist_orders"]["order_status"].equals(
            segunda.tabelas["olist_orders"]["order_status"]
        )


class TestCargaNoDuckDb:
    def test_carrega_as_nove_tabelas(self):
        import duckdb

        from sql_ecommerce.infrastructure.base_em_escala import carregar_no_duckdb

        conexao = duckdb.connect(":memory:")
        base = gerar(300, Semente(5))
        carregar_no_duckdb(conexao, base)
        total = conexao.execute("SELECT COUNT(*) FROM olist_orders").fetchone()[0]
        assert int(total) == 300
        conexao.close()

    def test_as_consultas_rodam_na_base_grande(self):
        """Prova que o esquema gerado é o mesmo que as consultas esperam."""
        import duckdb

        from sql_ecommerce.application.executor import listar, rodar_no_duckdb
        from sql_ecommerce.infrastructure.base_em_escala import carregar_no_duckdb

        conexao = duckdb.connect(":memory:")
        carregar_no_duckdb(conexao, gerar(500, Semente(3)))
        for consulta in listar():
            rodar_no_duckdb(conexao, consulta)
        conexao.close()


class TestProporcoesDaOlist:
    """Regressão: a recompra caía inteira numa pessoa só e o atraso passava
    de 40%. As duas coisas distorciam qualquer análise feita sobre a base."""

    @staticmethod
    def _entregues():
        from sql_ecommerce.infrastructure.base_em_escala import gerar

        tabelas = gerar(5_000).tabelas
        pedidos = tabelas["olist_orders"].merge(tabelas["olist_customers"], on="customer_id")
        return pedidos[pedidos["order_status"] == "delivered"]

    def test_recompra_fica_perto_de_tres_por_cento_e_espalhada(self):
        por_pessoa = self._entregues().groupby("customer_unique_id").size()
        assert 0.015 < (por_pessoa > 1).mean() < 0.05
        assert por_pessoa.max() <= 5

    def test_atraso_fica_na_ordem_de_grandeza_da_olist(self):
        entregues = self._entregues()
        atraso = (
            entregues["order_delivered_customer_date"] > entregues["order_estimated_delivery_date"]
        ).mean()
        assert 0.03 < atraso < 0.2
