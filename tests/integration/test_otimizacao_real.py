"""Medição de desempenho contra PostgreSQL real.

Estas funções só fazem sentido com banco: criar índice, derrubar índice e
comparar o antes com o depois. Testar com mock provaria que o mock funciona.

Usa uma base de 3 mil pedidos: grande o bastante para o planejador ter o que
decidir, pequena o bastante para o teste não demorar.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from shared.conexoes import banco_respondendo, motor_postgres
from shared.semente import Semente
from sql_ecommerce.application.executor import (
    PASTA_DDL,
    PASTA_INDICES,
    comandos_de,
    obter_consulta,
)
from sql_ecommerce.application.otimizacao import (
    comparar,
    criar_indices,
    medir,
    remover_indices,
)
from sql_ecommerce.infrastructure.base_em_escala import carregar_no_postgres, gerar

pytestmark = pytest.mark.integration

PEDIDOS_DO_TESTE = 3_000


@pytest.fixture(scope="module")
def banco_com_volume():
    """Base de 3 mil pedidos num esquema limpo."""
    motor = motor_postgres()
    if not banco_respondendo(motor):
        pytest.skip("PostgreSQL não responde na porta 55432. Rode: docker compose up -d")

    ddl = (PASTA_DDL / "01_esquema.sql").read_text(encoding="utf-8")
    with motor.begin() as conexao:
        for comando in comandos_de(ddl):
            conexao.execute(text(comando))

    carregar_no_postgres(motor, gerar(PEDIDOS_DO_TESTE, Semente(31)))
    return motor


@pytest.fixture(scope="module")
def sql_dos_indices() -> str:
    return (PASTA_INDICES / "01_indices.sql").read_text(encoding="utf-8")


class TestCarga:
    def test_os_pedidos_chegaram(self, banco_com_volume):
        with banco_com_volume.connect() as conexao:
            total = conexao.execute(text("SELECT COUNT(*) FROM olist_orders")).scalar_one()
        assert int(total) == PEDIDOS_DO_TESTE

    def test_os_itens_chegaram(self, banco_com_volume):
        with banco_com_volume.connect() as conexao:
            total = conexao.execute(text("SELECT COUNT(*) FROM olist_order_items")).scalar_one()
        assert int(total) > PEDIDOS_DO_TESTE

    def test_a_ordem_de_carga_respeitou_a_chave_estrangeira(self, banco_com_volume):
        """Se a ordem estivesse errada, a carga teria falhado inteira."""
        with banco_com_volume.connect() as conexao:
            orfaos = conexao.execute(
                text(
                    "SELECT COUNT(*) FROM olist_orders o "
                    "LEFT JOIN olist_customers c ON c.customer_id = o.customer_id "
                    "WHERE c.customer_id IS NULL"
                )
            ).scalar_one()
        assert int(orfaos) == 0


class TestCriarERemoverIndices:
    def test_cria_os_nove(self, banco_com_volume, sql_dos_indices):
        remover_indices(banco_com_volume, sql_dos_indices)
        criados = criar_indices(banco_com_volume, sql_dos_indices)
        # 9 CREATE INDEX mais 7 ANALYZE.
        assert criados == 16

        with banco_com_volume.connect() as conexao:
            nomes = {
                linha[0]
                for linha in conexao.execute(
                    text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")
                )
            }
        assert "ix_orders_entregues" in nomes

    def test_remove_os_nove(self, banco_com_volume, sql_dos_indices):
        criar_indices(banco_com_volume, sql_dos_indices)
        removidos = remover_indices(banco_com_volume, sql_dos_indices)
        assert removidos == 9

        with banco_com_volume.connect() as conexao:
            nomes = {
                linha[0]
                for linha in conexao.execute(
                    text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")
                )
            }
        assert "ix_orders_entregues" not in nomes

    def test_remover_duas_vezes_nao_quebra(self, banco_com_volume, sql_dos_indices):
        remover_indices(banco_com_volume, sql_dos_indices)
        remover_indices(banco_com_volume, sql_dos_indices)

    def test_criar_duas_vezes_nao_quebra(self, banco_com_volume, sql_dos_indices):
        """O IF NOT EXISTS é o que permite rodar o script de novo."""
        criar_indices(banco_com_volume, sql_dos_indices)
        criar_indices(banco_com_volume, sql_dos_indices)


class TestMedir:
    def test_devolve_tempos_e_plano(self, banco_com_volume):
        medicao = medir(banco_com_volume, obter_consulta(1), repeticoes=3)
        assert len(medicao.tempos_em_ms) == 2  # a primeira é descartada
        assert all(tempo > 0 for tempo in medicao.tempos_em_ms)
        assert "Execution Time" in medicao.plano

    def test_uma_repeticao_nao_descarta(self, banco_com_volume):
        medicao = medir(banco_com_volume, obter_consulta(3), repeticoes=1)
        assert len(medicao.tempos_em_ms) == 1

    def test_o_plano_traz_buffers(self, banco_com_volume):
        """BUFFERS mostra leitura de disco contra leitura de cache, que é o
        que explica diferença de tempo entre execuções."""
        medicao = medir(banco_com_volume, obter_consulta(1), repeticoes=2)
        assert "Buffers" in medicao.plano or "shared" in medicao.plano

    def test_guarda_o_numero_e_o_nome_da_consulta(self, banco_com_volume):
        medicao = medir(banco_com_volume, obter_consulta(12), repeticoes=2)
        assert medicao.numero == 12
        assert medicao.nome == "recompra"


class TestComparar:
    @pytest.fixture(scope="class")
    def comparacoes(self, banco_com_volume, sql_dos_indices):
        """Mede duas consultas: uma pontual e uma agregada."""
        from pathlib import Path

        from sql_ecommerce.application.executor import Consulta

        pontual = Consulta(
            901,
            "busca_pontual",
            Path("memoria"),
            "SELECT order_id FROM olist_orders WHERE customer_id = 'cli00001500'",
        )
        agregada = obter_consulta(1)
        return comparar(banco_com_volume, [pontual, agregada], sql_dos_indices)

    def test_mede_as_duas(self, comparacoes):
        assert len(comparacoes) == 2

    def test_a_consulta_pontual_passa_a_usar_indice(self, comparacoes):
        """O ponto central da seção de otimização, verificado pelo plano.

        A primeira versão deste teste exigia ganho de tempo acima de 20%, e
        falhava de vez em quando. O motivo não era defeito do código: medição
        de tempo é instável por natureza, ainda mais numa base de 3 mil
        linhas, onde a consulta já é rápida o bastante sem índice.

        O que é determinístico é a decisão do planejador. Se ele trocou
        varredura sequencial por busca em índice, o índice está sendo usado,
        e isso não depende de quanto a máquina estava ocupada.

        O ganho de tempo continua sendo medido e publicado em
        docs/otimizacao.md, onde ele é informação, não critério de aprovação.
        """
        pontual = comparacoes[901]
        assert pontual.antes.faz_varredura_completa, "sem índice a consulta deveria varrer a tabela"
        assert pontual.depois.usa_indice, "com índice a consulta deveria usá-lo"
        assert pontual.mudou_de_plano

    def test_o_ganho_de_tempo_e_registrado(self, comparacoes):
        """O número existe e é finito. Não se exige um piso, pelo motivo
        explicado no teste acima."""
        import math

        pontual = comparacoes[901]
        assert math.isfinite(pontual.ganho_percentual)
        assert pontual.vezes_mais_rapido > 0

    def test_a_agregacao_continua_varrendo_a_tabela(self, comparacoes):
        """O outro lado da história, que o documento registra.

        Agregação sobre a base inteira não se beneficia de índice, e o
        planejador sabe disso: ele continua escolhendo varredura sequencial
        mesmo com o índice disponível. Verificar a escolha dele é mais
        estável que verificar o tempo."""
        agregada = comparacoes[1]
        assert agregada.depois.faz_varredura_completa

    def test_os_tempos_sao_positivos(self, comparacoes):
        for comparacao in comparacoes.values():
            assert comparacao.antes.mediana_em_ms > 0
            assert comparacao.depois.mediana_em_ms > 0

    def test_o_resultado_nao_muda_com_indice(self, banco_com_volume, comparacoes):
        """Índice que muda resultado é defeito grave. Este teste roda depois
        de comparar, com os índices já criados."""
        from sql_ecommerce.application.executor import rodar_no_postgres

        df = rodar_no_postgres(banco_com_volume, obter_consulta(3))
        total = int(df["pedidos"].sum())
        assert total == PEDIDOS_DO_TESTE
