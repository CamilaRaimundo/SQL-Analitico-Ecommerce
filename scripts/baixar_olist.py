"""Baixa o dataset real da Olist do Kaggle.

O dataset nao e versionado neste repositorio por duas razoes. A licenca e
CC BY-NC-SA 4.0, com share-alike, entao redistribuir obrigaria a mesma
licenca no repositorio inteiro. E sao cerca de 120 MB, que nao cabem num
repositorio de portfolio.

Os testes nao dependem deste download: eles rodam contra a base de teste em
src/sql_ecommerce/infrastructure/fixture.py, que reproduz o esquema com
valores conhecidos. Este script existe para quem quiser rodar as consultas
sobre o dado real.

## Como obter a credencial

1. Entre em kaggle.com com sua conta.
2. Account > API > Create New Token. Isso baixa um kaggle.json.
3. Coloque em %USERPROFILE%\\.kaggle\\kaggle.json (Windows) ou
   ~/.kaggle/kaggle.json (Linux e Mac).

## Sem credencial

Baixe a mao em
https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
e descompacte os nove CSVs em data/raw/.

## Atribuicao exigida pela licenca

Olist and Andre Sionek, Brazilian E-Commerce Public Dataset by Olist, Kaggle,
2018. Licenca CC BY-NC-SA 4.0.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "data" / "raw"

DATASET = "olistbr/brazilian-ecommerce"

# Nome do arquivo no Kaggle e nome da tabela correspondente.
ARQUIVOS = {
    "olist_customers_dataset.csv": "olist_customers",
    "olist_sellers_dataset.csv": "olist_sellers",
    "olist_products_dataset.csv": "olist_products",
    "product_category_name_translation.csv": "product_category_translation",
    "olist_orders_dataset.csv": "olist_orders",
    "olist_order_items_dataset.csv": "olist_order_items",
    "olist_order_payments_dataset.csv": "olist_order_payments",
    "olist_order_reviews_dataset.csv": "olist_order_reviews",
    "olist_geolocation_dataset.csv": "olist_geolocation",
}


def tem_credencial() -> bool:
    """Diz se a credencial do Kaggle esta configurada."""
    if os.getenv("KAGGLE_USERNAME") and os.getenv("KAGGLE_KEY"):
        return True
    caminho = Path.home() / ".kaggle" / "kaggle.json"
    return caminho.exists()


def baixar() -> int:
    """Baixa e descompacta. Devolve o codigo de saida."""
    if not tem_credencial():
        print("Credencial do Kaggle nao encontrada.")
        print()
        print("Opcao 1: configure a credencial")
        print("  kaggle.com > Account > API > Create New Token")
        print(f"  salve em {Path.home() / '.kaggle' / 'kaggle.json'}")
        print()
        print("Opcao 2: baixe a mao")
        print(f"  https://www.kaggle.com/datasets/{DATASET}")
        print(f"  descompacte os CSVs em {DESTINO}")
        print()
        print("Os testes nao precisam deste download: eles usam a base de")
        print("teste em src/sql_ecommerce/infrastructure/fixture.py.")
        return 1

    try:
        from kaggle.api.kaggle_api_extended import KaggleApi
    except ImportError:
        print("Pacote kaggle nao instalado. Rode: uv add --dev kaggle")
        return 1

    DESTINO.mkdir(parents=True, exist_ok=True)
    api = KaggleApi()
    api.authenticate()
    print(f"baixando {DATASET} para {DESTINO}...")
    api.dataset_download_files(DATASET, path=str(DESTINO), unzip=True)

    faltando = [nome for nome in ARQUIVOS if not (DESTINO / nome).exists()]
    if faltando:
        print(f"arquivos que nao chegaram: {faltando}")
        return 1

    print("baixado:")
    for nome in sorted(ARQUIVOS):
        tamanho = (DESTINO / nome).stat().st_size / (1024 * 1024)
        print(f"  {nome:<45} {tamanho:6.1f} MB")

    print()
    print("Atribuicao exigida pela licenca CC BY-NC-SA 4.0:")
    print("  Olist and Andre Sionek, Brazilian E-Commerce Public Dataset by")
    print("  Olist, Kaggle, 2018.")
    return 0


if __name__ == "__main__":
    sys.exit(baixar())
