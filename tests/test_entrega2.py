import unittest

import pandas as pd

from processamento.normalizador import (
    normalizar_dataframe_produtos,
    normalizar_referencia,
)


class TestEntrega2(unittest.TestCase):
    def test_t06_abreviacoes_e_remocao_de_termos_genericos(self) -> None:
        df = pd.DataFrame(
            [
                {
                    "codigo": 1,
                    "nome": "kit rolamento tras p/ roda",
                    "categoria": "suspensão",
                    "marca": "padrão",
                    "genero": "linha leve",
                    "ref_principal": "ab-123",
                    "refs_secundarias": [" cd/9 ", "ef.10"],
                    "estoque_atual": "2,500",
                    "qtd_avarias": "0",
                }
            ]
        )

        df_norm = normalizar_dataframe_produtos(df)
        registro = df_norm.iloc[0]

        self.assertEqual(registro["nome"], "ROLAMENTO TRASEIRA PARA RODA")
        self.assertEqual(registro["categoria"], "SUSPENSAO")
        self.assertEqual(registro["marca"], "PADRAO")
        self.assertEqual(registro["genero"], "LINHA LEVE")
        self.assertEqual(registro["estoque_atual"], 2.5)

    def test_normalizacao_referencia_em_principal_e_secundarias(self) -> None:
        df = pd.DataFrame(
            [
                {
                    "codigo": 2,
                    "nome": "PASTILHA DE FREIO",
                    "ref_principal": " ref-12/ab ",
                    "refs_secundarias": [" 00-1 ", "XY/99", None, ""],
                }
            ]
        )

        df_norm = normalizar_dataframe_produtos(df)
        registro = df_norm.iloc[0]

        self.assertEqual(registro["ref_principal"], "REF12AB")
        self.assertEqual(registro["refs_secundarias"], ["001", "XY99"])

    def test_referencia_vazia_ou_nula(self) -> None:
        self.assertIsNone(normalizar_referencia(None))
        self.assertIsNone(normalizar_referencia("   "))
        self.assertEqual(normalizar_referencia(" A-B.C/1 "), "ABC1")


if __name__ == "__main__":
    unittest.main()
