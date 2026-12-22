from __future__ import annotations

import json
from pathlib import Path
import re
import unicodedata

import pandas as pd

TERMOS_GENERICOS = {"KIT", "CJ", "CONJ", "JOGO"}


def _texto_ou_none(valor: object) -> str | None:
    if valor is None or pd.isna(valor):
        return None
    texto = str(valor).strip()
    if not texto or texto.upper() == "NAN":
        return None
    return texto


def _sem_acentos(texto: str) -> str:
    normalizado = unicodedata.normalize("NFKD", texto)
    return "".join(ch for ch in normalizado if not unicodedata.combining(ch))


def _normalizar_espacos(texto: str) -> str:
    return " ".join(texto.split())


def _normalizar_numero(valor: object) -> float | None:
    texto = _texto_ou_none(valor)
    if texto is None:
        return None

    texto = texto.replace(" ", "")
    if "," in texto and "." in texto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        texto = texto.replace(",", ".")

    try:
        return float(texto)
    except ValueError:
        return None


def _carregar_abreviacoes_padrao() -> dict[str, str]:
    caminho_padrao = Path(__file__).resolve().parents[1] / "config" / "abreviacoes.json"
    with caminho_padrao.open("r", encoding="utf-8") as arquivo:
        return json.load(arquivo)


def _aplicar_abreviacoes(texto: str, abreviacoes: dict[str, str]) -> str:
    resultado = texto
    itens = sorted(
        abreviacoes.items(),
        key=lambda item: len(_sem_acentos(item[0]).upper()),
        reverse=True,
    )

    for chave, valor in itens:
        chave_norm = _normalizar_espacos(_sem_acentos(chave).upper())
        valor_norm = _normalizar_espacos(_sem_acentos(valor).upper())

        if re.fullmatch(r"[A-Z0-9 ]+", chave_norm):
            padrao = rf"(?<!\w){re.escape(chave_norm)}(?!\w)"
            resultado = re.sub(padrao, valor_norm, resultado)
        else:
            resultado = resultado.replace(chave_norm, valor_norm)

    return resultado


def normalizar_texto(texto: object, abreviacoes: dict[str, str]) -> str | None:
    base = _texto_ou_none(texto)
    if base is None:
        return None

    base = _normalizar_espacos(_sem_acentos(base).upper())
    base = _aplicar_abreviacoes(base, abreviacoes)
    base = re.sub(r"[^A-Z0-9\s]", " ", base)
    base = _normalizar_espacos(base)

    tokens = [token for token in base.split(" ") if token not in TERMOS_GENERICOS]
    if not tokens:
        return None

    return " ".join(tokens)


def normalizar_referencia(referencia: object) -> str | None:
    texto = _texto_ou_none(referencia)
    if texto is None:
        return None

    texto = _sem_acentos(texto).upper().strip()
    texto = re.sub(r"[^A-Z0-9]", "", texto)
    return texto or None


def normalizar_lista_referencias(referencias: object) -> list[str]:
    if referencias is None or (isinstance(referencias, float) and pd.isna(referencias)):
        return []

    if isinstance(referencias, list):
        valores = referencias
    else:
        valores = [referencias]

    normalizadas: list[str] = []
    for referencia in valores:
        ref = normalizar_referencia(referencia)
        if ref:
            normalizadas.append(ref)
    return normalizadas


def normalizar_dataframe_produtos(
    df_produtos: pd.DataFrame,
    abreviacoes: dict[str, str] | None = None,
) -> pd.DataFrame:
    abrevs = abreviacoes or _carregar_abreviacoes_padrao()
    df_normalizado = df_produtos.copy()

    for coluna in ["nome", "categoria", "marca", "genero", "unidade"]:
        if coluna in df_normalizado.columns:
            df_normalizado[coluna] = df_normalizado[coluna].apply(
                lambda valor: normalizar_texto(valor, abrevs)
            )

    if "ref_principal" in df_normalizado.columns:
        df_normalizado["ref_principal"] = df_normalizado["ref_principal"].apply(
            normalizar_referencia
        )

    if "refs_secundarias" in df_normalizado.columns:
        df_normalizado["refs_secundarias"] = df_normalizado["refs_secundarias"].apply(
            normalizar_lista_referencias
        )

    if "estoque_atual" in df_normalizado.columns:
        df_normalizado["estoque_atual"] = df_normalizado["estoque_atual"].apply(_normalizar_numero)

    if "qtd_avarias" in df_normalizado.columns:
        df_normalizado["qtd_avarias"] = df_normalizado["qtd_avarias"].apply(_normalizar_numero)

    return df_normalizado.astype(object).where(pd.notna(df_normalizado), None)
