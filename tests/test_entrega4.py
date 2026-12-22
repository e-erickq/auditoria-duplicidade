from __future__ import annotations

from datetime import datetime
from pathlib import Path
import tempfile
import unittest

import pandas as pd
from openpyxl import load_workbook

from exportacao.excel_writer import (
    COLUNAS_RELATORIO,
    exportar_relatorio_excel,
    gerar_caminho_relatorio,
    validar_abertura_excel,
)


class TestEntrega4(unittest.TestCase):
    def test_formato_nome_arquivo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            caminho = gerar_caminho_relatorio(
                diretorio_saida=tmp_dir,
                referencia_tempo=datetime(2026, 3, 28, 14, 5, 9),
            )
            self.assertEqual(caminho.name, "relatorio_20260328_140509.xlsx")
            self.assertEqual(Path(tmp_dir), caminho.parent)

    def test_exporta_colunas_validacao_e_destaque(self) -> None:
        df = pd.DataFrame(
            [
                {
                    "grupo_suspeito": "G001",
                    "codigo_a": 10,
                    "nome_a": "CABO ACELERADOR",
                    "ref_a": "ABC123",
                    "estoque_a": 2.0,
                    "codigo_b": 20,
                    "nome_b": "CABO ACELERADOR VW",
                    "ref_b": "ABC123",
                    "estoque_b": -1.0,
                    "score_final": 90,
                    "classificacao": "Alta suspeita",
                    "justificativa": "referencia identica",
                    "estoque_total_grupo": 1.0,
                    "estoque_fragmentado": True,
                    "status_revisao": "suspeito",
                },
                {
                    "grupo_suspeito": "G002",
                    "codigo_a": 30,
                    "nome_a": "FILTRO",
                    "ref_a": "ZZ9",
                    "estoque_a": 1.0,
                    "codigo_b": 31,
                    "nome_b": "FILTRO AR",
                    "ref_b": "ZZ8",
                    "estoque_b": 1.0,
                    "score_final": 45,
                    "classificacao": "Baixa prioridade",
                    "justificativa": "match parcial",
                    "estoque_total_grupo": 2.0,
                    "estoque_fragmentado": False,
                    "status_revisao": "suspeito",
                },
            ]
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            caminho = exportar_relatorio_excel(
                df,
                diretorio_saida=tmp_dir,
                referencia_tempo=datetime(2026, 3, 28, 14, 5, 9),
            )

            self.assertTrue(caminho.exists())
            self.assertTrue(validar_abertura_excel(caminho))

            wb = load_workbook(caminho)
            ws = wb["suspeitos"]

            cabecalho = [ws.cell(row=1, column=i).value for i in range(1, len(COLUNAS_RELATORIO) + 1)]
            self.assertListEqual(cabecalho, COLUNAS_RELATORIO)

            validacoes = list(ws.data_validations.dataValidation)
            self.assertTrue(any(v.type == "list" for v in validacoes))
            self.assertTrue(
                any(
                    v.formula1 == '"suspeito,confirmado igual,rejeitado,revisar depois"'
                    for v in validacoes
                )
            )

            validacao_status = next(
                v for v in validacoes
                if v.formula1 == '"suspeito,confirmado igual,rejeitado,revisar depois"'
            )
            self.assertIn("O2:O3", str(validacao_status.sqref))

            # A regra deve ser de formula (avalia a linha inteira), nao de comparacao
            # com o valor da propria celula, e cobrir da coluna A ate a O.
            regras_destaque = [
                (faixa.sqref, regra)
                for faixa, lista_regras in ws.conditional_formatting._cf_rules.items()
                for regra in lista_regras
                if "$N2=TRUE" in (regra.formula or [])
            ]
            self.assertEqual(len(regras_destaque), 1)
            faixa, regra = regras_destaque[0]
            self.assertEqual(regra.type, "expression")
            self.assertEqual(str(faixa), "A2:O3")
            self.assertEqual(regra.dxf.fill.bgColor.rgb, "FFF9E79F")


if __name__ == "__main__":
    unittest.main()
