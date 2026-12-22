from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

COLUNAS_RELATORIO = [
    "grupo_suspeito",
    "codigo_a",
    "nome_a",
    "ref_a",
    "estoque_a",
    "codigo_b",
    "nome_b",
    "ref_b",
    "estoque_b",
    "score_final",
    "classificacao",
    "justificativa",
    "estoque_total_grupo",
    "estoque_fragmentado",
    "status_revisao",
]

STATUS_REVISAO_OPCOES = [
    "suspeito",
    "confirmado igual",
    "rejeitado",
    "revisar depois",
]

COR_AMARELA_DESTAQUE = "FFF9E79F"


def gerar_caminho_relatorio(
    diretorio_saida: str | Path | None = None,
    referencia_tempo: datetime | None = None,
) -> Path:
    base = Path(diretorio_saida) if diretorio_saida else Path(__file__).resolve().parents[1] / "saida"
    base.mkdir(parents=True, exist_ok=True)

    momento = referencia_tempo or datetime.now()
    nome = f"relatorio_{momento.strftime('%Y%m%d_%H%M%S')}.xlsx"
    return base / nome


def _preparar_dataframe_para_exportacao(df_suspeitos: pd.DataFrame) -> pd.DataFrame:
    df = df_suspeitos.copy()

    for coluna in COLUNAS_RELATORIO:
        if coluna not in df.columns:
            if coluna == "status_revisao":
                df[coluna] = "suspeito"
            else:
                df[coluna] = None

    df = df[COLUNAS_RELATORIO]
    df["status_revisao"] = df["status_revisao"].fillna("suspeito")
    return df.astype(object).where(pd.notna(df), None)


def _ajustar_largura_colunas(ws) -> None:
    for idx, coluna in enumerate(COLUNAS_RELATORIO, start=1):
        valores = [str(coluna)]
        for linha in range(2, ws.max_row + 1):
            valor = ws.cell(row=linha, column=idx).value
            if valor is not None:
                valores.append(str(valor))
        largura = min(max(len(v) for v in valores) + 2, 80)
        ws.column_dimensions[get_column_letter(idx)].width = largura


def _aplicar_validacao_status(ws) -> None:
    coluna_status = COLUNAS_RELATORIO.index("status_revisao") + 1
    letra_status = get_column_letter(coluna_status)

    validacao = DataValidation(
        type="list",
        formula1='"suspeito,confirmado igual,rejeitado,revisar depois"',
        allow_blank=False,
    )
    ws.add_data_validation(validacao)

    if ws.max_row >= 2:
        validacao.add(f"{letra_status}2:{letra_status}{ws.max_row}")
    else:
        validacao.add(f"{letra_status}2:{letra_status}2")


def _aplicar_destaque_estoque_fragmentado(ws) -> None:
    coluna_fragmentado = COLUNAS_RELATORIO.index("estoque_fragmentado") + 1
    letra_fragmentado = get_column_letter(coluna_fragmentado)
    faixa_linhas = f"A2:{get_column_letter(len(COLUNAS_RELATORIO))}{max(ws.max_row, 2)}"

    regra = FormulaRule(
        formula=[f"${letra_fragmentado}2=TRUE"],
        fill=PatternFill(fill_type="solid", start_color=COR_AMARELA_DESTAQUE, end_color=COR_AMARELA_DESTAQUE),
    )
    ws.conditional_formatting.add(faixa_linhas, regra)


def exportar_relatorio_excel(
    df_suspeitos: pd.DataFrame,
    caminho_arquivo: str | Path | None = None,
    diretorio_saida: str | Path | None = None,
    referencia_tempo: datetime | None = None,
) -> Path:
    caminho = Path(caminho_arquivo) if caminho_arquivo else gerar_caminho_relatorio(diretorio_saida, referencia_tempo)
    caminho.parent.mkdir(parents=True, exist_ok=True)

    df_relatorio = _preparar_dataframe_para_exportacao(df_suspeitos)

    workbook = Workbook()
    ws = workbook.active
    ws.title = "suspeitos"
    ws.append(COLUNAS_RELATORIO)

    for registro in df_relatorio.itertuples(index=False, name=None):
        ws.append(list(registro))

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUNAS_RELATORIO))}{max(ws.max_row, 1)}"

    _aplicar_validacao_status(ws)
    _aplicar_destaque_estoque_fragmentado(ws)
    _ajustar_largura_colunas(ws)

    workbook.save(caminho)
    return caminho


def validar_abertura_excel(caminho_arquivo: str | Path) -> bool:
    try:
        load_workbook(Path(caminho_arquivo))
        return True
    except Exception:
        return False
