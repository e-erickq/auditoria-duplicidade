from __future__ import annotations

import argparse
from pathlib import Path

from exportacao.excel_writer import exportar_relatorio_excel
from ingestao.csv_reader import ler_multiplos_csv
from processamento.agrupador import gerar_suspeitos
from processamento.normalizador import normalizar_dataframe_produtos


def main() -> None:
    parser = argparse.ArgumentParser(description="Auditoria ERP - Pipeline completo")
    parser.add_argument(
        "arquivos",
        nargs="+",
        help="Caminhos dos CSVs exportados do ERP.",
    )
    parser.add_argument(
        "--categorias",
        default="config/categorias_compativeis.json",
        help="Caminho da tabela de compatibilidade de categorias.",
    )
    parser.add_argument(
        "--saida",
        default=None,
        help="Diretorio de saida do relatorio Excel (padrao: ./saida).",
    )
    args = parser.parse_args()

    caminhos = [Path(caminho) for caminho in args.arquivos]
    df_produtos = ler_multiplos_csv(caminhos)
    df_normalizado = normalizar_dataframe_produtos(df_produtos)
    df_suspeitos = gerar_suspeitos(df_normalizado, caminho_categorias=args.categorias)
    caminho_excel = exportar_relatorio_excel(df_suspeitos, diretorio_saida=args.saida)

    print(f"Total de produtos lidos: {len(df_normalizado)}")
    print(f"Total de suspeitos encontrados: {len(df_suspeitos)}")
    print(f"Arquivo Excel gerado: {caminho_excel}")


if __name__ == "__main__":
    main()
