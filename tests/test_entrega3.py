import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from processamento.agrupador import gerar_suspeitos
from processamento.score import pontuar_referencia


def _df_base() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "codigo": 1,
                "nome": "FILTRO DE OLEO MOTOR",
                "categoria": "FILTRO",
                "marca": "M1",
                "genero": "GOL",
                "ref_principal": "ABC123",
                "refs_secundarias": ["X1"],
                "estoque_atual": 5.0,
            },
            {
                "codigo": 2,
                "nome": "FILTRO OLEO",
                "categoria": "FILTRO",
                "marca": "M1",
                "genero": "GOL",
                "ref_principal": "ABC123",
                "refs_secundarias": ["X2"],
                "estoque_atual": -1.0,
            },
            {
                "codigo": 3,
                "nome": "PASTILHA FREIO DIANTEIRA",
                "categoria": "FREIO",
                "marca": "M2",
                "genero": "UNO",
                "ref_principal": "ZZ999",
                "refs_secundarias": [],
                "estoque_atual": 2.0,
            },
            {
                "codigo": 4,
                "nome": "PASTILHA FREIO",
                "categoria": "FREIO",
                "marca": "M2",
                "genero": "UNO",
                "ref_principal": "ZZ998",
                "refs_secundarias": [],
                "estoque_atual": 2.0,
            },
            {
                "codigo": 5,
                "nome": "FILTRO AR",
                "categoria": "FILTRO",
                "marca": "M3",
                "genero": "GOL",
                "ref_principal": "REF12345ABC",
                "refs_secundarias": [],
                "estoque_atual": 3.0,
            },
            {
                "codigo": 6,
                "nome": "FILTRO AR",
                "categoria": "FILTRO",
                "marca": "M3",
                "genero": "GOL",
                "ref_principal": "REF12345",
                "refs_secundarias": [],
                "estoque_atual": 4.0,
            },
            {
                "codigo": 7,
                "nome": "FECHADURA TAMPA TRASEIRA",
                "categoria": "FECHADURA",
                "marca": "M4",
                "genero": "PALIO",
                "ref_principal": "FEC100",
                "refs_secundarias": [],
                "estoque_atual": 1.0,
            },
            {
                "codigo": 8,
                "nome": "MOTOR ELETRICO PORTA",
                "categoria": "MOTOR",
                "marca": "M4",
                "genero": "PALIO",
                "ref_principal": "MTR100",
                "refs_secundarias": [],
                "estoque_atual": 1.0,
            },
        ]
    )


def _config_temporaria(path: Path, regra_padrao: str = "MESMA_CATEGORIA") -> Path:
    conteudo = {
        "regra_padrao": regra_padrao,
        "equivalencias": {},
        "compativeis": {
            "FILTRO": ["FILTRO"],
            "FREIO": ["FREIO"],
            "FECHADURA": ["FECHADURA"],
            "MOTOR": ["MOTOR"],
        },
    }
    path.write_text(json.dumps(conteudo), encoding="utf-8")
    return path


class TestEntrega3(unittest.TestCase):
    def test_regra_referencia_mutuamente_exclusiva(self) -> None:
        pontos, tipo, _ = pontuar_referencia("REF12345", "REF12345ABC")
        self.assertEqual(pontos, 30)
        self.assertEqual(tipo, "truncada")

    def test_carrega_tabela_compatibilidade_em_tempo_execucao(self) -> None:
        df = _df_base()
        with tempfile.TemporaryDirectory() as tmp_dir:
            caminho = _config_temporaria(Path(tmp_dir) / "categorias.json", regra_padrao="NENHUMA")
            resultado = gerar_suspeitos(df, caminho_categorias=caminho)

        # Sem regra_padrao, so pares explicitos na tabela entram.
        self.assertTrue((resultado["codigo_a"] != 7).all())

    def test_t01_t04_t10_e_rn011(self) -> None:
        df = _df_base()
        with tempfile.TemporaryDirectory() as tmp_dir:
            caminho = _config_temporaria(Path(tmp_dir) / "categorias.json")
            resultado = gerar_suspeitos(df, caminho_categorias=caminho)

            # Recalcula sem fragmentacao para validar que a flag nao altera score.
            df_sem_fragmentacao = df.copy()
            df_sem_fragmentacao.loc[df_sem_fragmentacao["codigo"] == 2, "estoque_atual"] = 1.0
            resultado_sem_fragmentacao = gerar_suspeitos(df_sem_fragmentacao, caminho_categorias=caminho)

        # T01: mesma referencia com nomes diferentes (codigos 1 e 2)
        par_12 = resultado[
            ((resultado["codigo_a"] == 1) & (resultado["codigo_b"] == 2))
            | ((resultado["codigo_a"] == 2) & (resultado["codigo_b"] == 1))
        ]
        self.assertFalse(par_12.empty)
        self.assertGreaterEqual(int(par_12.iloc[0]["score_final"]), 40)

        # T04: estoque fragmentado deve ser flag separada do score
        self.assertTrue(bool(par_12.iloc[0]["estoque_fragmentado"]))
        par_12_sem_fragmentacao = resultado_sem_fragmentacao[
            ((resultado_sem_fragmentacao["codigo_a"] == 1) & (resultado_sem_fragmentacao["codigo_b"] == 2))
            | ((resultado_sem_fragmentacao["codigo_a"] == 2) & (resultado_sem_fragmentacao["codigo_b"] == 1))
        ]
        self.assertFalse(par_12_sem_fragmentacao.empty)
        self.assertFalse(bool(par_12_sem_fragmentacao.iloc[0]["estoque_fragmentado"]))
        self.assertEqual(
            int(par_12.iloc[0]["score_final"]),
            int(par_12_sem_fragmentacao.iloc[0]["score_final"]),
        )

        # T10: referencia truncada deve entrar no corte RN011
        par_56 = resultado[
            ((resultado["codigo_a"] == 5) & (resultado["codigo_b"] == 6))
            | ((resultado["codigo_a"] == 6) & (resultado["codigo_b"] == 5))
        ]
        self.assertFalse(par_56.empty)
        self.assertGreaterEqual(int(par_56.iloc[0]["score_final"]), 40)

        # RN011: nenhum resultado abaixo de 40 permanece
        self.assertTrue((resultado["score_final"] >= 40).all())

    def test_t05_categorias_distintas_nao_comparam(self) -> None:
        df = _df_base()
        with tempfile.TemporaryDirectory() as tmp_dir:
            caminho = _config_temporaria(Path(tmp_dir) / "categorias.json")
            resultado = gerar_suspeitos(df, caminho_categorias=caminho)

        # FECHADURA (7) e MOTOR (8) nao devem aparecer como par suspeito.
        par_78 = resultado[
            ((resultado["codigo_a"] == 7) & (resultado["codigo_b"] == 8))
            | ((resultado["codigo_a"] == 8) & (resultado["codigo_b"] == 7))
        ]
        self.assertTrue(par_78.empty)


if __name__ == "__main__":
    unittest.main()
