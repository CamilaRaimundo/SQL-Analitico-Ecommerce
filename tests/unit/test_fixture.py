"""Testes da base de teste.

Testar a fixture parece excessivo até alguém mexer nela sem perceber que uma
consulta dependia daquela linha específica. Estes testes fixam as
características que foram colocadas de propósito.
"""

from __future__ import annotations

import pytest

from sql_ecommerce.infrastructure.fixture import ESPERADO, montar


@pytest.fixture(scope="module")
def tabelas():
    return montar().como_dicionario()


class TestEstrutura:
    def test_as_nove_tabelas_existem(self, tabelas):
        assert len(tabelas) == 9

    @pytest.mark.parametrize(
        "nome",
        [
            "olist_customers",
            "olist_sellers",
            "olist_products",
            "product_category_translation",
            "olist_orders",
            "olist_order_items",
            "olist_order_payments",
            "olist_order_reviews",
            "olist_geolocation",
        ],
    )
    def test_cada_tabela_tem_linha(self, tabelas, nome):
        assert len(tabelas[nome]) > 0, nome

    def test_as_colunas_batem_com_o_ddl(self, tabelas):
        """Coluna a mais ou a menos quebraria a carga no PostgreSQL."""
        from sql_ecommerce.application.executor import PASTA_DDL

        ddl = (PASTA_DDL / "01_esquema.sql").read_text(encoding="utf-8").lower()
        for nome, df in tabelas.items():
            for coluna in df.columns:
                assert coluna.lower() in ddl, f"{nome}.{coluna} não está no DDL"


class TestCaracteristicasPropositais:
    """Cada uma destas existe porque uma consulta depende dela."""

    def test_uma_pessoa_tem_dois_customer_id(self, tabelas):
        """Sem isso, as consultas 12 e 25 não teriam o que provar."""
        clientes = tabelas["olist_customers"]
        contagem = clientes.groupby("customer_unique_id").size()
        assert (contagem > 1).any()
        assert int(contagem.max()) == 2

    def test_um_pedido_tem_tres_itens(self, tabelas):
        """Sem isso, o ticket médio seria igual ao preço do item."""
        itens = tabelas["olist_order_items"]
        por_pedido = itens.groupby("order_id").size()
        assert int(por_pedido.max()) == ESPERADO["itens_do_ord_01"] == 3

    def test_um_pedido_tem_dois_pagamentos(self, tabelas):
        """É o que faz a consulta 18 ter fan-out para medir."""
        pagamentos = tabelas["olist_order_payments"]
        por_pedido = pagamentos.groupby("order_id").size()
        assert int(por_pedido.max()) == ESPERADO["pagamentos_do_ord_02"] == 2

    def test_tem_pedido_cancelado(self, tabelas):
        assert "canceled" in set(tabelas["olist_orders"]["order_status"])

    def test_tem_pedido_em_processamento(self, tabelas):
        assert "processing" in set(tabelas["olist_orders"]["order_status"])

    def test_tem_pedido_atrasado(self, tabelas):
        pedidos = tabelas["olist_orders"]
        entregues = pedidos[pedidos["order_status"] == "delivered"]
        atrasados = entregues[
            entregues["order_delivered_customer_date"] > entregues["order_estimated_delivery_date"]
        ]
        assert len(atrasados) == 1

    def test_tem_pedido_adiantado(self, tabelas):
        pedidos = tabelas["olist_orders"]
        entregues = pedidos[pedidos["order_status"] == "delivered"]
        adiantados = entregues[
            entregues["order_delivered_customer_date"] < entregues["order_estimated_delivery_date"]
        ]
        assert len(adiantados) >= 4

    def test_tem_produto_sem_categoria(self, tabelas):
        """A consulta 24 mede o tamanho deste buraco."""
        assert tabelas["olist_products"]["product_category_name"].isna().any()

    def test_tem_categoria_sem_traducao(self, tabelas):
        """O LEFT JOIN da consulta 4 precisa ter o que provar."""
        categorias = set(tabelas["olist_products"]["product_category_name"].dropna())
        traduzidas = set(tabelas["product_category_translation"]["product_category_name"])
        assert categorias - traduzidas

    def test_tem_cliente_sem_pedido_entregue(self, tabelas):
        """A consulta 23 procura exatamente isto."""
        clientes = set(tabelas["olist_customers"]["customer_id"])
        pedidos = tabelas["olist_orders"]
        com_entrega = set(pedidos[pedidos["order_status"] == "delivered"]["customer_id"])
        assert clientes - com_entrega

    def test_tem_vendedor_no_mesmo_estado_e_em_outro(self, tabelas):
        """A consulta 17 compara os dois casos."""
        estados_de_cliente = set(tabelas["olist_customers"]["customer_state"])
        estados_de_vendedor = set(tabelas["olist_sellers"]["seller_state"])
        assert estados_de_cliente & estados_de_vendedor
        assert estados_de_vendedor - estados_de_cliente or estados_de_cliente - estados_de_vendedor

    def test_tem_nota_baixa_e_nota_alta(self, tabelas):
        notas = set(tabelas["olist_order_reviews"]["review_score"])
        assert 1 in notas
        assert 5 in notas

    def test_o_prefixo_de_cep_se_repete_na_geolocalizacao(self, tabelas):
        """É por isso que essa tabela nunca entra em JOIN direto."""
        geo = tabelas["olist_geolocation"]
        assert geo["geolocation_zip_code_prefix"].duplicated().any()


class TestIntegridade:
    def test_todo_pedido_tem_cliente(self, tabelas):
        clientes = set(tabelas["olist_customers"]["customer_id"])
        assert set(tabelas["olist_orders"]["customer_id"]) <= clientes

    def test_todo_item_tem_pedido(self, tabelas):
        pedidos = set(tabelas["olist_orders"]["order_id"])
        assert set(tabelas["olist_order_items"]["order_id"]) <= pedidos

    def test_todo_item_tem_produto(self, tabelas):
        produtos = set(tabelas["olist_products"]["product_id"])
        assert set(tabelas["olist_order_items"]["product_id"]) <= produtos

    def test_todo_item_tem_vendedor(self, tabelas):
        vendedores = set(tabelas["olist_sellers"]["seller_id"])
        assert set(tabelas["olist_order_items"]["seller_id"]) <= vendedores

    def test_todo_pagamento_tem_pedido(self, tabelas):
        pedidos = set(tabelas["olist_orders"]["order_id"])
        assert set(tabelas["olist_order_payments"]["order_id"]) <= pedidos

    def test_toda_avaliacao_tem_pedido(self, tabelas):
        pedidos = set(tabelas["olist_orders"]["order_id"])
        assert set(tabelas["olist_order_reviews"]["order_id"]) <= pedidos

    def test_nenhum_id_de_pedido_repetido(self, tabelas):
        assert tabelas["olist_orders"]["order_id"].is_unique

    def test_a_chave_do_item_e_unica(self, tabelas):
        itens = tabelas["olist_order_items"]
        assert not itens.duplicated(subset=["order_id", "order_item_id"]).any()

    def test_a_chave_do_pagamento_e_unica(self, tabelas):
        pagamentos = tabelas["olist_order_payments"]
        assert not pagamentos.duplicated(subset=["order_id", "payment_sequential"]).any()


class TestValoresEsperados:
    def test_pedidos_entregues(self, tabelas):
        pedidos = tabelas["olist_orders"]
        entregues = len(pedidos[pedidos["order_status"] == "delivered"])
        assert entregues == ESPERADO["pedidos_entregues"]

    def test_total_de_pedidos(self, tabelas):
        assert len(tabelas["olist_orders"]) == ESPERADO["pedidos_totais"]

    def test_receita_total(self, tabelas):
        pedidos = tabelas["olist_orders"]
        entregues = set(pedidos[pedidos["order_status"] == "delivered"]["order_id"])
        itens = tabelas["olist_order_items"]
        dos_entregues = itens[itens["order_id"].isin(entregues)]
        total = (dos_entregues["price"] + dos_entregues["freight_value"]).sum()
        assert float(total) == pytest.approx(ESPERADO["receita_total"])

    def test_receita_de_produto_e_de_frete(self, tabelas):
        pedidos = tabelas["olist_orders"]
        entregues = set(pedidos[pedidos["order_status"] == "delivered"]["order_id"])
        itens = tabelas["olist_order_items"]
        dos_entregues = itens[itens["order_id"].isin(entregues)]
        assert float(dos_entregues["price"].sum()) == pytest.approx(
            ESPERADO["receita_produto_total"]
        )
        assert float(dos_entregues["freight_value"].sum()) == pytest.approx(
            ESPERADO["receita_frete_total"]
        )

    def test_pessoas_distintas(self, tabelas):
        pedidos = tabelas["olist_orders"]
        entregues = pedidos[pedidos["order_status"] == "delivered"]
        clientes = tabelas["olist_customers"].set_index("customer_id")
        pessoas = clientes.loc[entregues["customer_id"], "customer_unique_id"].nunique()
        assert int(pessoas) == ESPERADO["pessoas_distintas"]

    def test_a_soma_dos_esperados_e_coerente(self):
        """produto + frete = total. Se alguém mudar um, o teste pega."""
        assert ESPERADO["receita_produto_total"] + ESPERADO["receita_frete_total"] == pytest.approx(
            ESPERADO["receita_total"]
        )

    def test_o_ticket_bate_com_receita_sobre_pedidos(self):
        assert ESPERADO["receita_total"] / ESPERADO["pedidos_entregues"] == pytest.approx(
            ESPERADO["ticket_medio"]
        )

    def test_a_taxa_de_recompra_bate(self):
        esperada = 100.0 * ESPERADO["pessoas_com_recompra"] / ESPERADO["pessoas_distintas"]
        assert esperada == pytest.approx(ESPERADO["taxa_de_recompra"])


class TestCargaNoDuckDb:
    def test_cria_as_nove_tabelas(self, conexao):
        nomes = {
            linha[0]
            for linha in conexao.execute(
                "SELECT table_name FROM information_schema.tables"
            ).fetchall()
        }
        assert len(nomes & set(montar().como_dicionario())) == 9

    def test_as_linhas_chegam(self, conexao):
        total = conexao.execute("SELECT COUNT(*) FROM olist_orders").fetchone()[0]
        assert int(total) == ESPERADO["pedidos_totais"]

    def test_os_tipos_de_data_sobrevivem(self, conexao):
        resultado = conexao.execute(
            "SELECT order_purchase_timestamp FROM olist_orders WHERE order_id = 'ord-01'"
        ).fetchone()[0]
        assert resultado.year == 2018
        assert resultado.month == 1
