"""Medicao de desempenho com EXPLAIN ANALYZE.

A diferenca entre dizer "criei indices" e provar que eles serviram esta aqui.
Este modulo roda a mesma consulta antes e depois de criar os indices, com
EXPLAIN ANALYZE, e guarda o plano e o tempo dos dois.

Tres cuidados que separam uma medicao honesta de um numero bonito:

1. EXPLAIN sozinho devolve a estimativa do planejador, nao o tempo real.
   So EXPLAIN ANALYZE executa de verdade. Reportar a estimativa como se fosse
   medicao e o erro mais comum nesse tipo de comparacao.

2. A primeira execucao de uma consulta sofre com cache frio e sai mais lenta
   sem que isso diga nada sobre o indice. Por isso roda-se algumas vezes e
   usa-se a mediana, descartando a primeira.

3. Indice so ajuda quando a consulta le uma parte pequena da tabela. Em
   varredura completa ele atrapalha, e e honesto registrar quando isso
   acontece em vez de esconder o caso.
"""

from __future__ import annotations

import statistics
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import text

from shared.registro import obter

if TYPE_CHECKING:
    from sqlalchemy import Engine

    from sql_ecommerce.application.executor import Consulta

_log = obter("p3.otimizacao")

REPETICOES = 5
DESCARTAR_PRIMEIRA = True


@dataclass(frozen=True)
class Medicao:
    """Resultado de medir uma consulta."""

    numero: int
    nome: str
    tempos_em_ms: list[float]
    plano: str

    @property
    def mediana_em_ms(self) -> float:
        return statistics.median(self.tempos_em_ms)

    @property
    def menor_em_ms(self) -> float:
        return min(self.tempos_em_ms)

    @property
    def usa_indice(self) -> bool:
        """Se o plano menciona varredura por indice.

        Procura os tres nomes que o PostgreSQL usa. Nao basta procurar
        "Index": "Index Scan" e "Bitmap Index Scan" usam indice, mas a palavra
        tambem aparece em outras partes do plano.
        """
        return any(
            marca in self.plano for marca in ("Index Scan", "Index Only Scan", "Bitmap Index Scan")
        )

    @property
    def faz_varredura_completa(self) -> bool:
        return "Seq Scan" in self.plano


@dataclass(frozen=True)
class Comparacao:
    """Antes e depois de criar os indices."""

    antes: Medicao
    depois: Medicao

    @property
    def ganho_percentual(self) -> float:
        """Quanto o tempo caiu, em porcentagem.

        Positivo significa que ficou mais rapido. Negativo acontece e e
        registrado: indice pode atrasar consulta que le a tabela inteira.
        """
        if self.antes.mediana_em_ms == 0:
            return 0.0
        return (
            100.0
            * (self.antes.mediana_em_ms - self.depois.mediana_em_ms)
            / self.antes.mediana_em_ms
        )

    @property
    def vezes_mais_rapido(self) -> float:
        if self.depois.mediana_em_ms == 0:
            return 1.0
        return self.antes.mediana_em_ms / self.depois.mediana_em_ms

    @property
    def mudou_de_plano(self) -> bool:
        return self.antes.usa_indice != self.depois.usa_indice


def medir(motor: Engine, consulta: Consulta, repeticoes: int = REPETICOES) -> Medicao:
    """Roda a consulta com EXPLAIN ANALYZE e guarda tempo e plano."""
    tempos: list[float] = []
    plano = ""

    with motor.connect() as conexao:
        for tentativa in range(repeticoes):
            inicio = time.perf_counter()
            resultado = conexao.execute(
                text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) {consulta.sql.rstrip().rstrip(';')}")
            )
            linhas = [linha[0] for linha in resultado.fetchall()]
            decorrido = (time.perf_counter() - inicio) * 1000
            if tentativa == 0 and DESCARTAR_PRIMEIRA and repeticoes > 1:
                # Cache frio: a primeira nao entra na mediana.
                plano = "\n".join(linhas)
                continue
            tempos.append(decorrido)
            plano = "\n".join(linhas)

    return Medicao(consulta.numero, consulta.nome, tempos, plano)


def criar_indices(motor: Engine, sql: str) -> int:
    """Cria os indices e devolve quantos comandos rodaram."""
    from sql_ecommerce.application.executor import comandos_de

    comandos = comandos_de(sql)
    with motor.begin() as conexao:
        for comando in comandos:
            conexao.execute(text(comando))
    _log.info("indices criados", extra={"comandos": len(comandos)})
    return len(comandos)


def remover_indices(motor: Engine, sql: str) -> int:
    """Desfaz os indices, para medir o estado anterior.

    Extrai o nome de cada indice do proprio script de criacao, em vez de
    manter uma segunda lista que alguem esqueceria de atualizar.
    """
    import re

    nomes = re.findall(r"CREATE INDEX IF NOT EXISTS (\w+)", sql)
    with motor.begin() as conexao:
        for nome in nomes:
            conexao.execute(text(f"DROP INDEX IF EXISTS {nome}"))
    return len(nomes)


def comparar(
    motor: Engine, consultas: list[Consulta], sql_dos_indices: str
) -> dict[int, Comparacao]:
    """Mede todas as consultas sem indice e com indice."""
    remover_indices(motor, sql_dos_indices)
    with motor.begin() as conexao:
        conexao.execute(text("ANALYZE"))

    antes = {c.numero: medir(motor, c) for c in consultas}

    criar_indices(motor, sql_dos_indices)
    depois = {c.numero: medir(motor, c) for c in consultas}

    return {numero: Comparacao(antes[numero], depois[numero]) for numero in antes}
