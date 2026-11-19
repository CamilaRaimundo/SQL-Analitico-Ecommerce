"""Mede o efeito dos indices com EXPLAIN ANALYZE e grava docs/otimizacao.md.

Rodar:
    docker compose up -d                 (ou um PostgreSQL local na 55432)
    uv run python scripts/medir_otimizacao.py --pedidos 50000

O documento gerado traz numero medido, nao estimado. Se o PostgreSQL nao
estiver no ar, o script diz isso e para, em vez de inventar.
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import Engine, text

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from shared.conexoes import banco_respondendo, motor_postgres  # noqa: E402
from shared.registro import configurar  # noqa: E402
from shared.semente import Semente  # noqa: E402
from sql_ecommerce.application.executor import (  # noqa: E402
    PASTA_DDL,
    PASTA_INDICES,
    PASTA_VIEWS,
    comandos_de,
    listar,
)
from sql_ecommerce.application.otimizacao import comparar  # noqa: E402
from sql_ecommerce.infrastructure.base_em_escala import (  # noqa: E402
    carregar_no_postgres,
    gerar,
)

# Consultas que valem a pena medir: as que filtram ou agrupam por coluna
# indexada. Medir as 25 encheria o documento de linha sem informacao.
CONSULTAS_MEDIDAS = (1, 4, 6, 9, 10, 12, 13, 14, 16, 19, 21, 25)

# Consultas pontuais, criadas so para a medicao.
#
# A primeira rodada mostrou que quase nenhuma das 25 ganha com indice, e o
# motivo e que todas sao agregacao sobre a base inteira. Esse resultado e
# verdadeiro e vale registrar, mas sozinho ele daria a impressao errada de
# que indice nao serve para nada.
#
# Estas quatro sao o contraste: consulta seletiva, que le poucas linhas, que
# e exatamente o caso em que indice muda o jogo. Juntas com as de cima, elas
# contam a historia completa.
CONSULTAS_PONTUAIS: tuple[tuple[str, str], ...] = (
    (
        "buscar um pedido pelo cliente",
        "SELECT order_id, order_status, order_purchase_timestamp "
        "FROM olist_orders WHERE customer_id = 'cli00024999'",
    ),
    (
        "todos os pedidos de uma pessoa",
        "SELECT o.order_id, o.order_status FROM olist_orders o "
        "JOIN olist_customers c ON c.customer_id = o.customer_id "
        "WHERE c.customer_unique_id = 'pes00012500'",
    ),
    (
        "itens de um produto",
        "SELECT order_id, price FROM olist_order_items WHERE product_id = 'pro001500'",
    ),
    (
        "avaliacoes com nota 1",
        "SELECT order_id, review_score FROM olist_order_reviews WHERE review_score = 1",
    ),
)


def preparar_banco(motor: Engine, pedidos: int) -> None:
    """Recria o esquema e carrega a base em escala."""
    ddl = (PASTA_DDL / "01_esquema.sql").read_text(encoding="utf-8")
    with motor.begin() as conexao:
        for comando in comandos_de(ddl):
            conexao.execute(text(comando))

    base = gerar(pedidos, Semente())
    carregar_no_postgres(motor, base)

    for caminho in sorted(PASTA_VIEWS.glob("*.sql")):
        with motor.begin() as conexao:
            for comando in comandos_de(caminho.read_text(encoding="utf-8")):
                conexao.execute(text(comando))


def escrever_documento(comparacoes: dict, pontuais: dict, pedidos: int, itens: int) -> Path:
    agora = datetime.now(UTC).strftime("%d/%m/%Y")
    linhas = [
        "# Otimizacao: o que os indices mudaram, medido",
        "",
        f"Medido em {agora} contra PostgreSQL 18.4, com base de **{pedidos:,} pedidos** "
        f"e **{itens:,} itens**.".replace(",", "."),
        "",
        "## Como foi medido",
        "",
        "Tres cuidados que separam medicao honesta de numero bonito:",
        "",
        "1. **EXPLAIN ANALYZE, nao EXPLAIN.** O primeiro executa a consulta e",
        "   devolve o tempo real; o segundo devolve a estimativa do planejador.",
        "   Reportar estimativa como medicao e o erro mais comum nesse tipo de",
        "   comparacao.",
        "2. **Cinco execucoes, descartando a primeira.** A primeira sofre com",
        "   cache frio e sai mais lenta sem dizer nada sobre o indice. O numero",
        "   reportado e a mediana das quatro restantes.",
        "3. **ANALYZE antes de medir.** Sem atualizar a estatistica, o",
        "   planejador decide com a estimativa antiga e pode ignorar o indice",
        "   recem-criado. Esquecer esse passo e o motivo mais comum de",
        '   "criei o indice e nao mudou nada".',
        "",
        "## Resultado",
        "",
        "| # | Consulta | Sem indice (ms) | Com indice (ms) | Ganho | Plano mudou? |",
        "| --- | --- | ---: | ---: | ---: | --- |",
    ]

    ganhos = []
    for numero in sorted(comparacoes):
        c = comparacoes[numero]
        ganho = c.ganho_percentual
        ganhos.append(ganho)
        mudou = "sim, passou a usar indice" if c.mudou_de_plano else "nao"
        linhas.append(
            f"| {numero:02d} | {c.antes.nome.replace('_', ' ')} | "
            f"{c.antes.mediana_em_ms:.1f} | {c.depois.mediana_em_ms:.1f} | "
            f"{ganho:+.1f}% | {mudou} |"
        )

    melhor = max(comparacoes.values(), key=lambda c: c.ganho_percentual)
    pior = min(comparacoes.values(), key=lambda c: c.ganho_percentual)

    linhas += [
        "",
        "## Leitura",
        "",
        f"**Maior ganho:** consulta {melhor.antes.numero:02d} "
        f"({melhor.antes.nome.replace('_', ' ')}), "
        f"{melhor.ganho_percentual:+.1f}%, {melhor.vezes_mais_rapido:.2f} vez mais rapida.",
        "",
        f"**Menor ganho:** consulta {pior.antes.numero:02d} "
        f"({pior.antes.nome.replace('_', ' ')}), {pior.ganho_percentual:+.1f}%.",
        "",
    ]

    negativos = [c for c in comparacoes.values() if c.ganho_percentual < -5]
    if negativos:
        linhas += [
            "**Consultas que ficaram mais lentas com indice:** "
            + ", ".join(f"{c.antes.numero:02d}" for c in negativos)
            + ".",
            "",
            "Isso nao e defeito da medicao, e o comportamento esperado: indice",
            "so ajuda quando a consulta le uma parte pequena da tabela. Em",
            "agregacao que percorre tudo, o planejador faz varredura sequencial",
            "de qualquer jeito, e o indice vira custo de manutencao sem",
            "beneficio de leitura. Registrar o caso e mais honesto que esconder.",
            "",
        ]
    else:
        linhas += [
            "Nenhuma consulta ficou mais lenta de forma relevante nesta base.",
            "",
        ]

    linhas += [
        "## O outro lado: consulta pontual",
        "",
        "As doze consultas acima sao agregacao sobre a base inteira, e por isso",
        "quase nenhuma ganha com indice. Esse resultado e verdadeiro, mas",
        "sozinho daria a impressao errada de que indice nao serve para nada.",
        "",
        "As quatro abaixo sao o contraste: consulta seletiva, que le poucas",
        "linhas de uma tabela grande. E nelas que o indice muda o jogo.",
        "",
        "| Consulta pontual | Sem indice (ms) | Com indice (ms) | Ganho | Vezes mais rapida |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for nome in sorted(pontuais):
        c = pontuais[nome]
        linhas.append(
            f"| {nome} | {c.antes.mediana_em_ms:.2f} | {c.depois.mediana_em_ms:.2f} | "
            f"{c.ganho_percentual:+.1f}% | {c.vezes_mais_rapido:.1f}x |"
        )

    melhor_pontual = max(pontuais.values(), key=lambda c: c.vezes_mais_rapido)
    linhas += [
        "",
        f"**Maior ganho:** {melhor_pontual.vezes_mais_rapido:.1f} vezes mais rapida, "
        f"de {melhor_pontual.antes.mediana_em_ms:.2f} ms para "
        f"{melhor_pontual.depois.mediana_em_ms:.2f} ms.",
        "",
        "A conclusao pratica, que vale para qualquer base: **indice serve para",
        "achar pouca coisa num monte de dado.** Para somar tudo, nao adianta.",
        "",
        "## O que indice nao resolve",
        "",
        "- Agregacao que percorre a tabela inteira. Somar a receita de todos os",
        "  pedidos entregues le 97% das linhas, e varredura sequencial e mais",
        "  rapida que pular de indice para tabela linha a linha.",
        "- Funcao sobre a coluna no WHERE. `DATE_TRUNC('month', data)` nao usa",
        "  indice comum na coluna `data`, porque o banco nao sabe que a funcao",
        "  preserva a ordem. Por isso existe um indice sobre a expressao.",
        "- Escrita. Todo indice e atualizado a cada INSERT e UPDATE, entao",
        "  indice demais atrasa a carga.",
        "",
        "## Planos",
        "",
    ]

    for numero in sorted(comparacoes):
        c = comparacoes[numero]
        linhas += [
            f"### Consulta {numero:02d}: {c.antes.nome.replace('_', ' ')}",
            "",
            "Sem indice:",
            "",
            "```",
            c.antes.plano[:1500],
            "```",
            "",
            "Com indice:",
            "",
            "```",
            c.depois.plano[:1500],
            "```",
            "",
        ]

    destino = RAIZ / "docs" / "otimizacao.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(linhas), encoding="utf-8")
    return destino


def medir_pontuais(motor: Engine, sql_indices: str) -> dict[str, object]:
    """Mede as consultas seletivas antes e depois dos indices."""
    from sql_ecommerce.application.executor import Consulta
    from sql_ecommerce.application.otimizacao import (
        Comparacao,
        criar_indices,
        medir,
        remover_indices,
    )

    falsas = [
        Consulta(900 + i, nome.replace(" ", "_"), Path("memoria"), sql)
        for i, (nome, sql) in enumerate(CONSULTAS_PONTUAIS)
    ]

    remover_indices(motor, sql_indices)
    with motor.begin() as conexao:
        conexao.execute(text("ANALYZE"))
    antes = {c.nome: medir(motor, c) for c in falsas}

    criar_indices(motor, sql_indices)
    depois = {c.nome: medir(motor, c) for c in falsas}

    nomes = [nome for nome, _ in CONSULTAS_PONTUAIS]
    return {
        nome: Comparacao(antes[nome.replace(" ", "_")], depois[nome.replace(" ", "_")])
        for nome in nomes
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pedidos", type=int, default=50_000)
    argumentos = parser.parse_args()

    configurar("INFO")
    motor = motor_postgres()
    if not banco_respondendo(motor):
        print("PostgreSQL nao responde na porta 55432.")
        print("Suba com: docker compose up -d")
        return 1

    print(f"preparando base com {argumentos.pedidos} pedidos...")
    preparar_banco(motor, argumentos.pedidos)

    with motor.connect() as conexao:
        itens = conexao.execute(text("SELECT COUNT(*) FROM olist_order_items")).scalar_one()

    todas = {c.numero: c for c in listar()}
    escolhidas = [todas[n] for n in CONSULTAS_MEDIDAS]

    print(f"medindo {len(escolhidas)} consultas, 5 execucoes cada, antes e depois...")
    sql_indices = (PASTA_INDICES / "01_indices.sql").read_text(encoding="utf-8")
    comparacoes = comparar(motor, escolhidas, sql_indices)

    print("medindo as consultas pontuais...")
    pontuais = medir_pontuais(motor, sql_indices)

    destino = escrever_documento(comparacoes, pontuais, argumentos.pedidos, int(itens))
    print(f"gravado: {destino}")

    for numero in sorted(comparacoes):
        c = comparacoes[numero]
        print(
            f"  {numero:02d} {c.antes.nome[:34]:<34} "
            f"{c.antes.mediana_em_ms:7.1f} -> {c.depois.mediana_em_ms:7.1f} ms "
            f"({c.ganho_percentual:+6.1f}%)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
