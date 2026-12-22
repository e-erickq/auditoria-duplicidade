import csv
import tempfile
import unittest
from pathlib import Path

from ingestao.csv_reader import ler_csv_produtos, ler_multiplos_csv

COLUNAS_ERP = [
    "CODIGO",
    "DESCRICAO",
    "REFERENCIA",
    "COR",
    "CATEGORIA",
    "GENERO",
    "TAMANHO",
    "FORNECEDOR",
    "MARCA",
    "NCM",
    "CEST",
    "QUANTIDADE",
    "VENDA",
    "CUSTO",
    "COMPRA",
    "ATACADO",
    "CST",
    "CFOP",
    "EAN",
    "EAN13_OBJ",
]


def escrever_csv(path_csv: Path, linhas: list[dict[str, str]]) -> None:
    with path_csv.open("w", encoding="latin-1", newline="") as arquivo:
        writer = csv.DictWriter(arquivo, fieldnames=COLUNAS_ERP, delimiter=";")
        writer.writeheader()
        for linha in linhas:
            writer.writerow({coluna: linha.get(coluna, "") for coluna in COLUNAS_ERP})


class TestEntrega1A(unittest.TestCase):
    def test_mapeamento_basico_com_estoque_negativo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            arquivo = Path(tmp_dir) / "lote1.csv"
            escrever_csv(
                arquivo,
                [
                    {
                        "CODIGO": "10",
                        "DESCRICAO": "FILTRO DE OLEO",
                        "REFERENCIA": "AB123 / XY9",
                        "COR": "UN",
                        "CATEGORIA": "FILTRO",
                        "GENERO": "LINHA LEVE",
                        "TAMANHO": "UN",
                        "MARCA": "BOSCH",
                        "QUANTIDADE": "-2,500",
                        "EAN": "7891234567890",
                    }
                ],
            )

            df = ler_csv_produtos(arquivo)
            registro = df.iloc[0]

            self.assertEqual(registro["codigo"], 10)
            self.assertEqual(registro["nome"], "FILTRO DE OLEO")
            self.assertEqual(registro["categoria"], "FILTRO")
            self.assertEqual(registro["marca"], "BOSCH")
            self.assertEqual(registro["genero"], "LINHA LEVE")
            self.assertEqual(registro["ref_principal"], "AB123")
            self.assertEqual(registro["refs_secundarias"], ["XY9"])
            self.assertEqual(registro["ean"], "7891234567890")
            self.assertEqual(registro["unidade"], "UN")
            self.assertEqual(registro["estoque_atual"], -2.5)
            self.assertEqual(registro["arquivo_origem"], "lote1.csv")

    def test_descricao_em_quatro_segmentos_prioriza_modelo_secao11(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            arquivo = Path(tmp_dir) / "lote2.csv"
            escrever_csv(
                arquivo,
                [
                    {
                        "CODIGO": "20",
                        "DESCRICAO": "ROLAMENTO / ROLAMENTO / SKF / SUSPENSAO",
                        "REFERENCIA": "REF-200",
                        "CATEGORIA": "NAO_USAR",
                        "MARCA": "NAO_USAR",
                        "GENERO": "NAO_USAR",
                        "TAMANHO": "UN",
                        "QUANTIDADE": "1.000",
                    }
                ],
            )

            df = ler_csv_produtos(arquivo)
            registro = df.iloc[0]

            self.assertEqual(registro["nome"], "ROLAMENTO")
            self.assertEqual(registro["categoria"], "ROLAMENTO")
            self.assertEqual(registro["marca"], "SKF")
            self.assertEqual(registro["genero"], "SUSPENSAO")

    def test_campos_ausentes_ficam_none_sem_quebrar_fluxo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            arquivo = Path(tmp_dir) / "lote3.csv"
            escrever_csv(
                arquivo,
                [
                    {
                        "CODIGO": "30",
                        "DESCRICAO": "TERMINAL DE DIRECAO",
                        "REFERENCIA": "",
                        "COR": "",
                        "TAMANHO": "",
                        "CATEGORIA": "DIRECAO",
                        "MARCA": "TRW",
                        "GENERO": "SUSPENSAO",
                        "QUANTIDADE": "0",
                        "EAN": "",
                    }
                ],
            )

            df = ler_csv_produtos(arquivo)
            registro = df.iloc[0]

            self.assertIsNone(registro["ref_principal"])
            self.assertEqual(registro["refs_secundarias"], [])
            self.assertIsNone(registro["ean"])
            self.assertIsNone(registro["unidade"])

    def test_t09_multiplos_lotes_preservando_arquivo_origem(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            arquivo_a = Path(tmp_dir) / "lote_a.csv"
            arquivo_b = Path(tmp_dir) / "lote_b.csv"

            escrever_csv(
                arquivo_a,
                [
                    {
                        "CODIGO": "100",
                        "DESCRICAO": "PASTILHA FREIO",
                        "REFERENCIA": "P100",
                        "CATEGORIA": "FREIO",
                        "GENERO": "DIANTEIRO",
                        "MARCA": "COBREQ",
                        "TAMANHO": "UN",
                        "QUANTIDADE": "3",
                    }
                ],
            )

            escrever_csv(
                arquivo_b,
                [
                    {
                        "CODIGO": "100",
                        "DESCRICAO": "PASTILHA FREIO",
                        "REFERENCIA": "P100",
                        "CATEGORIA": "FREIO",
                        "GENERO": "DIANTEIRO",
                        "MARCA": "COBREQ",
                        "TAMANHO": "UN",
                        "QUANTIDADE": "5",
                    }
                ],
            )

            consolidado = ler_multiplos_csv([arquivo_a, arquivo_b])

            self.assertEqual(len(consolidado), 2)
            self.assertSetEqual(set(consolidado["arquivo_origem"]), {"lote_a.csv", "lote_b.csv"})


if __name__ == "__main__":
    unittest.main()
