"""Cada consulta devolve exatamente o resultado esperado.

Este é o arquivo que dá valor ao projeto. Rodar uma consulta e ver que "não
deu erro" não prova nada: SQL errado quase sempre roda. O que prova é
comparar com um número calculado à mão.

Todos os valores esperados aqui foram conferidos no papel a partir da base de
teste, e a conta está escrita no comentário de cada um.
"""

from __future__ import annotations

import pytest

from sql_ecommerce.application.executor import obter_consulta, rodar_no_duckdb


@pytest.fixture
def rodar(conexao):
    def _rodar(numero: int) -> object:
        return rodar_no_duckdb(conexao, obter_consulta(numero))

    return _rodar


class TestConsulta01ReceitaPorEstado:
    """SP: ord-01 (198) + ord-02 (220) + ord-06 (88) = 506
    RJ: ord-03 (175) + ord-05 (99) = 274
    MG: ord-04 (330)
    Total: 1.110. Cancelado (ord-07) e processando (ord-08) ficam de fora.
    """

    def test_tres_estados(self, rodar):
        assert len(rodar(1)) == 3

    @pytest.mark.parametrize(
        ("estado", "receita"), [("SP", 506.00), ("RJ", 274.00), ("MG", 330.00)]
    )
    def test_receita_por_estado(self, rodar, estado, receita):
        df = rodar(1).set_index("estado")
        assert float(df.loc[estado, "receita_total"]) == pytest.approx(receita)

    def test_sp_tem_tres_pedidos(self, rodar):
        df = rodar(1).set_index("estado")
        assert int(df.loc["SP", "pedidos"]) == 3

    def test_produto_mais_frete_da_o_total(self, rodar):
        df = rodar(1)
        soma = df["receita_produto"] + df["receita_frete"]
        assert soma.round(2).tolist() == df["receita_total"].round(2).tolist()

    def test_ordenado_do_maior_para_o_menor(self, rodar):
        receitas = rodar(1)["receita_total"].tolist()
        assert receitas == sorted(receitas, reverse=True)

    def test_o_cancelado_nao_entra(self, rodar):
        """ord-07 vale 550 e é de SP. Se entrasse, SP daria 1.056."""
        df = rodar(1).set_index("estado")
        assert float(df.loc["SP", "receita_total"]) != pytest.approx(1056.00)

    def test_total_geral(self, rodar):
        assert rodar(1)["receita_total"].sum() == pytest.approx(1110.00)


class TestConsulta02TicketMedio:
    """6 pedidos entregues, 1.110 no total: ticket de 185,00.
    8 itens em 6 pedidos: 1,33 item por pedido.
    """

    def test_ticket_medio(self, rodar):
        assert float(rodar(2)["ticket_medio"].iloc[0]) == pytest.approx(185.00)

    def test_pedidos(self, rodar):
        assert int(rodar(2)["pedidos"].iloc[0]) == 6

    def test_itens_por_pedido(self, rodar):
        assert float(rodar(2)["itens_por_pedido"].iloc[0]) == pytest.approx(1.33, abs=0.01)

    def test_mediana(self, rodar):
        """Valores: 88, 99, 198, 175, 220, 330 ordenados = 88, 99, 175, 198, 220, 330.
        Mediana entre 175 e 198 = 186,5."""
        assert float(rodar(2)["mediana_do_pedido"].iloc[0]) == pytest.approx(186.50)

    def test_a_media_do_item_seria_diferente(self, rodar, conexao):
        """Prova a armadilha: 1.110 / 8 itens = 138,75, não 185."""
        media_do_item = conexao.execute(
            """SELECT SUM(i.price + i.freight_value) / COUNT(*)
               FROM olist_orders o JOIN olist_order_items i ON i.order_id = o.order_id
               WHERE o.order_status = 'delivered'"""
        ).fetchone()[0]
        assert float(media_do_item) == pytest.approx(138.75)
        assert float(rodar(2)["ticket_medio"].iloc[0]) != pytest.approx(138.75)


class TestConsulta03PedidosPorStatus:
    """6 delivered, 1 canceled, 1 processing, de 8 pedidos."""

    def test_tres_status(self, rodar):
        assert len(rodar(3)) == 3

    def test_delivered_sao_seis(self, rodar):
        df = rodar(3).set_index("status")
        assert int(df.loc["delivered", "pedidos"]) == 6

    def test_percentual_de_delivered(self, rodar):
        df = rodar(3).set_index("status")
        assert float(df.loc["delivered", "percentual"]) == pytest.approx(75.00)

    def test_os_percentuais_somam_cem(self, rodar):
        assert rodar(3)["percentual"].sum() == pytest.approx(100.00, abs=0.01)

    def test_total_de_pedidos(self, rodar):
        assert int(rodar(3)["pedidos"].sum()) == 8


class TestConsulta04TopCategorias:
    """eletronicos: pro-01 (100 + 150) + pro-02 (50 + 90) = 390
    moveis: pro-03 (200 + 300) = 500
    livros: pro-04 (30)
    sem categoria: pro-05 (80)
    """

    def test_quatro_linhas(self, rodar):
        assert len(rodar(4)) == 4

    @pytest.mark.parametrize(
        ("categoria", "receita"),
        [
            ("furniture", 500.00),
            ("electronics", 390.00),
            ("livros", 30.00),
            ("sem categoria", 80.00),
        ],
    )
    def test_receita_por_categoria(self, rodar, categoria, receita):
        df = rodar(4).set_index("categoria")
        assert float(df.loc[categoria, "receita"]) == pytest.approx(receita)

    def test_categoria_sem_traducao_nao_some(self, rodar):
        """O LEFT JOIN é o que mantém "livros" no relatório."""
        assert "livros" in rodar(4)["categoria"].tolist()

    def test_produto_sem_categoria_aparece_marcado(self, rodar):
        assert "sem categoria" in rodar(4)["categoria"].tolist()

    def test_a_soma_bate_com_a_receita_de_produto(self, rodar):
        """1.000 de produto, sem o frete. A diferenca para os 1.110 da
        consulta 01 e exatamente o frete de 110, que esta consulta nao soma
        de proposito: categoria e caracteristica do produto, nao do envio."""
        assert rodar(4)["receita"].sum() == pytest.approx(1000.00)


class TestConsulta05TempoDeEntrega:
    """ord-01: 10/01 10:00 a 15/01 14:00 = 5,17 dias
    ord-02: 05/02 15:00 a 12/02 11:00 = 6,83
    ord-03: 10/02 09:00 a 25/02 16:00 = 15,29
    ord-04: 01/03 11:00 a 05/03 10:00 = 3,96
    ord-05: 15/03 14:00 a 22/03 13:00 = 6,96
    ord-06: 02/04 08:00 a 09/04 15:00 = 7,29
    Média = 7,58 dias.
    """

    def test_seis_pedidos(self, rodar):
        assert int(rodar(5)["pedidos_entregues"].iloc[0]) == 6

    def test_dias_medios_ate_entrega(self, rodar):
        assert float(rodar(5)["dias_ate_entrega"].iloc[0]) == pytest.approx(7.58, abs=0.05)

    def test_horas_ate_aprovar_sao_poucas(self, rodar):
        """Todas as aprovações são no mesmo dia da compra."""
        assert 0 < float(rodar(5)["horas_ate_aprovar"].iloc[0]) < 2

    def test_folga_media_sobre_a_estimativa(self, rodar):
        """Positivo significa que em média entregou antes do estimado."""
        assert float(rodar(5)["folga_sobre_a_estimativa"].iloc[0]) > 0


class TestConsulta06AtrasoNaEntrega:
    """Só ord-03 (RJ) atrasou: 25/02 contra 20/02 estimado = 5 dias.
    O HAVING corta estados com menos de 10 entregas, então na base de teste
    nenhum estado aparece. Isso é testado de propósito.
    """

    def test_having_corta_tudo_na_base_pequena(self, rodar):
        """O filtro existe para taxa com amostra minúscula não ir ao relatório."""
        assert len(rodar(6)) == 0

    def test_sem_o_having_o_rj_apareceria(self, conexao):
        sql = obter_consulta(6).sql.replace("HAVING COUNT(*) >= 10", "")
        df = conexao.execute(sql).fetchdf().set_index("estado")
        assert int(df.loc["RJ", "atrasados"]) == 1
        assert float(df.loc["RJ", "taxa_de_atraso"]) == pytest.approx(50.00)
        assert float(df.loc["RJ", "dias_de_atraso_medio"]) == pytest.approx(5.67, abs=0.1)

    def test_sem_o_having_sp_nao_tem_atraso(self, conexao):
        sql = obter_consulta(6).sql.replace("HAVING COUNT(*) >= 10", "")
        df = conexao.execute(sql).fetchdf().set_index("estado")
        assert int(df.loc["SP", "atrasados"]) == 0


class TestConsulta07FormasDePagamento:
    """credit_card: 198 + 200 + 330 + 99 + 550 = 1.377 em 5 transações
    boleto: 175 + 66 = 241
    voucher: 20
    debit_card: 88
    """

    def test_quatro_formas(self, rodar):
        assert len(rodar(7)) == 4

    @pytest.mark.parametrize(
        ("forma", "valor"),
        [("credit_card", 1377.00), ("boleto", 241.00), ("voucher", 20.00), ("debit_card", 88.00)],
    )
    def test_valor_por_forma(self, rodar, forma, valor):
        df = rodar(7).set_index("forma")
        assert float(df.loc[forma, "valor_total"]) == pytest.approx(valor)

    def test_credit_card_tem_cinco_transacoes(self, rodar):
        df = rodar(7).set_index("forma")
        assert int(df.loc["credit_card", "transacoes"]) == 5

    def test_maior_parcelamento(self, rodar):
        df = rodar(7).set_index("forma")
        assert int(df.loc["credit_card", "maior_parcelamento"]) == 10

    def test_inclui_pedido_cancelado(self, rodar):
        """A consulta não filtra status de propósito: ela descreve a forma de
        pagamento usada, e o cancelado também foi pago antes de cancelar."""
        assert rodar(7)["valor_total"].sum() == pytest.approx(1726.00)


class TestConsulta09RankingDeVendedores:
    """ven-01: 100 + 50 + 200 + 80 = 430
    ven-02: 30 + 150 + 90 = 270
    ven-03: 300
    """

    def test_tres_vendedores(self, rodar):
        assert len(rodar(9)) == 3

    @pytest.mark.parametrize(
        ("vendedor", "receita"), [("ven-01", 430.00), ("ven-03", 300.00), ("ven-02", 270.00)]
    )
    def test_receita_por_vendedor(self, rodar, vendedor, receita):
        df = rodar(9).set_index("vendedor")
        assert float(df.loc[vendedor, "receita"]) == pytest.approx(receita)

    def test_posicao_geral(self, rodar):
        df = rodar(9).set_index("vendedor")
        assert int(df.loc["ven-01", "posicao_geral"]) == 1
        assert int(df.loc["ven-03", "posicao_geral"]) == 2
        assert int(df.loc["ven-02", "posicao_geral"]) == 3

    def test_posicao_no_estado_reinicia(self, rodar):
        """Cada vendedor está num estado diferente, então todos são o primeiro."""
        assert set(rodar(9)["posicao_no_estado"]) == {1}

    def test_as_participacoes_somam_cem(self, rodar):
        assert rodar(9)["participacao"].sum() == pytest.approx(100.00, abs=0.01)


class TestConsulta10ReceitaMensal:
    """jan: 198, fev: 220 + 175 = 395, mar: 330 + 99 = 429, abr: 88."""

    def test_quatro_meses(self, rodar):
        assert len(rodar(10)) == 4

    def test_receita_de_cada_mes(self, rodar):
        assert rodar(10)["receita"].tolist() == pytest.approx([198.0, 395.0, 429.0, 88.0])

    def test_o_primeiro_mes_nao_tem_anterior(self, rodar):
        """O NULLIF é o que evita a divisão por zero aqui."""
        import pandas as pd

        assert pd.isna(rodar(10)["receita_mes_anterior"].iloc[0])
        assert pd.isna(rodar(10)["variacao_percentual"].iloc[0])

    def test_variacao_de_janeiro_para_fevereiro(self, rodar):
        """395 - 198 = 197; 197 / 198 = 99,49%."""
        df = rodar(10)
        assert float(df["variacao_em_reais"].iloc[1]) == pytest.approx(197.00)
        assert float(df["variacao_percentual"].iloc[1]) == pytest.approx(99.49, abs=0.01)

    def test_media_movel_do_terceiro_mes(self, rodar):
        """(198 + 395 + 429) / 3 = 340,67."""
        assert float(rodar(10)["media_movel_3_meses"].iloc[2]) == pytest.approx(340.67, abs=0.01)

    def test_ordenado_por_mes(self, rodar):
        meses = rodar(10)["mes"].tolist()
        assert meses == sorted(meses)


class TestConsulta12Recompra:
    """pes-01 tem ord-01 e ord-02, via cli-01 e cli-02. É a única com recompra.
    5 pessoas distintas, 1 com mais de um pedido: taxa de 20%.
    """

    def test_cinco_pessoas(self, rodar):
        assert int(rodar(12)["pessoas"].iloc[0]) == 5

    def test_uma_com_recompra(self, rodar):
        assert int(rodar(12)["compraram_mais_de_uma_vez"].iloc[0]) == 1

    def test_taxa_de_recompra(self, rodar):
        assert float(rodar(12)["taxa_de_recompra"].iloc[0]) == pytest.approx(20.00)

    def test_pedidos_por_pessoa(self, rodar):
        """6 pedidos para 5 pessoas = 1,2."""
        assert float(rodar(12)["pedidos_por_pessoa"].iloc[0]) == pytest.approx(1.2)

    def test_receita_de_recorrentes(self, rodar):
        """pes-01 gastou 198 + 220 = 418 de 1.110 = 37,66%."""
        assert float(rodar(12)["receita_de_recorrentes"].iloc[0]) == pytest.approx(37.66, abs=0.01)


class TestConsulta18FanOut:
    """A consulta que mede o erro de JOIN.

    Correto: 1.110. Errado: ord-02 tem 1 item e 2 pagamentos, então ele conta
    duas vezes: 1.110 + 220 = 1.330. Inflação de 19,82%.
    """

    def test_receita_correta(self, rodar):
        assert float(rodar(18)["receita_correta"].iloc[0]) == pytest.approx(1110.00)

    def test_receita_inflada(self, rodar):
        assert float(rodar(18)["receita_inflada"].iloc[0]) == pytest.approx(1330.00)

    def test_a_diferenca_e_o_pedido_duplicado(self, rodar):
        """220 é exatamente o valor de ord-02, contado uma vez a mais."""
        assert float(rodar(18)["diferenca"].iloc[0]) == pytest.approx(220.00)

    def test_percentual_de_inflacao(self, rodar):
        assert float(rodar(18)["percentual_de_inflacao"].iloc[0]) == pytest.approx(19.82, abs=0.01)

    def test_o_valor_pago_bate_com_a_receita_correta(self, rodar):
        """Na base de teste os dois batem; no dataset real há diferença de
        voucher e arredondamento, e a consulta comenta isso."""
        assert float(rodar(18)["valor_pago"].iloc[0]) == pytest.approx(1110.00)


class TestConsulta25ErroDoCustomerId:
    """A consulta que prova o erro.

    Pelo customer_id: 6 clientes, nenhum com mais de um pedido, taxa 0%.
    Pelo customer_unique_id: 5 pessoas, 1 com recompra, taxa 20%.
    """

    def test_contagem_errada(self, rodar):
        assert int(rodar(25)["clientes_pelo_customer_id"].iloc[0]) == 6

    def test_contagem_certa(self, rodar):
        assert int(rodar(25)["pessoas_pelo_unique_id"].iloc[0]) == 5

    def test_a_diferenca_e_de_um(self, rodar):
        assert int(rodar(25)["diferenca_na_contagem"].iloc[0]) == 1

    def test_a_taxa_errada_da_zero(self, rodar):
        """Este é o ponto: zero parece um número legítimo."""
        assert float(rodar(25)["taxa_errada"].iloc[0]) == pytest.approx(0.0)

    def test_a_taxa_certa_da_vinte(self, rodar):
        assert float(rodar(25)["taxa_certa"].iloc[0]) == pytest.approx(20.0)

    def test_as_duas_consultas_discordam(self, rodar):
        """Se um dia passarem a concordar, a base mudou e o exemplo perdeu o
        sentido: é melhor o teste avisar."""
        df = rodar(25)
        assert float(df["taxa_errada"].iloc[0]) != float(df["taxa_certa"].iloc[0])
