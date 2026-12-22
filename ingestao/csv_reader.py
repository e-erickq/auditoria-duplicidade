from __future__ import annotations

from decimal import Decimal, InvalidOperation
from pathlib import Path
import re
from typing import Iterable

import pandas as pd

COLUNAS_MODELO_INTERNO = [
    "codigo",
    "nome",
    "categoria",
    "marca",
    "genero",
    "ref_principal",
    "refs_secundarias",
    "ean",
    "unidade",
    "estoque_atual",
    "qtd_avarias",
    "arquivo_origem",
]


def _texto_ou_none(valor: object) -> str | None:
    if valor is None or pd.isna(valor):
        return None
    texto = str(valor).strip()
    if not texto or texto.upper() == "NAN":
        return None
    return texto


def _primeiro_valor_preenchido(*valores: object) -> str | None:
    for valor in valores:
        texto = _texto_ou_none(valor)
        if texto is not None:
            return texto
    return None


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


def _separar_descricao(descricao: object) -> tuple[str | None, str | None, str | None, str | None]:
    texto = _texto_ou_none(descricao)
    if texto is None:
        return None, None, None, None

    partes = [parte.strip() for parte in texto.split(" / ") if parte.strip()]
    if len(partes) >= 4:
        nome = " / ".join(partes[:-3]).strip() or None
        categoria = partes[-3]
        marca = partes[-2]
        genero = partes[-1]
        return nome, categoria, marca, genero

    return texto, None, None, None


def _separar_referencias(referencia: object) -> tuple[str | None, list[str]]:
    texto = _texto_ou_none(referencia)
    if texto is None:
        return None, []

    partes = [parte.strip() for parte in re.split(r"\s*/\s*", texto) if parte.strip()]
    if not partes:
        return None, []

    return partes[0], partes[1:]


def _scientific_notation_to_digits(valor: str) -> str | None:
    texto = valor.replace(",", ".")
    if not re.fullmatch(r"\d+(?:\.\d+)?E[+-]?\d+", texto, flags=re.IGNORECASE):
        return None

    try:
        decimal = Decimal(texto)
    except InvalidOperation:
        return None

    if decimal != decimal.to_integral_value():
        return None

    digitos = str(int(decimal))
    return digitos if len(digitos) >= 11 else None


def _extrair_ean(descricao: object, ean_coluna: object) -> str | None:
    candidato_coluna = _texto_ou_none(ean_coluna)
    if candidato_coluna:
        match_coluna = re.search(r"\d{11,}", candidato_coluna)
        if match_coluna:
            return match_coluna.group(0)

        convertido = _scientific_notation_to_digits(candidato_coluna)
        if convertido:
            return convertido

    candidato_descricao = _texto_ou_none(descricao)
    if not candidato_descricao:
        return None

    match_descricao = re.search(r"\d{11,}", candidato_descricao)
    return match_descricao.group(0) if match_descricao else None


def _mapear_linha_para_modelo(linha: pd.Series, arquivo_origem: str) -> dict[str, object]:
    nome, categoria_desc, marca_desc, genero_desc = _separar_descricao(linha.get("DESCRICAO"))
    ref_principal, refs_secundarias = _separar_referencias(linha.get("REFERENCIA"))
    codigo = _normalizar_numero(linha.get("CODIGO"))

    return {
        "codigo": int(codigo) if codigo is not None else None,
        "nome": nome,
        "categoria": _primeiro_valor_preenchido(categoria_desc, linha.get("CATEGORIA")),
        "marca": _primeiro_valor_preenchido(marca_desc, linha.get("MARCA")),
        "genero": _primeiro_valor_preenchido(genero_desc, linha.get("GENERO")),
        "ref_principal": ref_principal,
        "refs_secundarias": refs_secundarias,
        "ean": _extrair_ean(linha.get("DESCRICAO"), linha.get("EAN")),
        "unidade": _primeiro_valor_preenchido(
            linha.get("UNIDADE"),
            linha.get("TAMANHO"),
            linha.get("COR"),
        ),
        "estoque_atual": _normalizar_numero(linha.get("QUANTIDADE")),
        "qtd_avarias": _normalizar_numero(linha.get("QTD_AVARIAS")),
        "arquivo_origem": arquivo_origem,
    }


def ler_csv_produtos(caminho_arquivo: str | Path) -> pd.DataFrame:
    caminho = Path(caminho_arquivo)
    if not caminho.exists():
        raise FileNotFoundError(f"Arquivo nao encontrado: {caminho}")

    df_bruto = pd.read_csv(caminho, sep=";", encoding="latin-1", dtype=str)
    registros = [
        _mapear_linha_para_modelo(linha, caminho.name)
        for _, linha in df_bruto.iterrows()
    ]
    df_modelo = pd.DataFrame(registros, columns=COLUNAS_MODELO_INTERNO).astype(object)
    return df_modelo.where(pd.notna(df_modelo), None)


def ler_multiplos_csv(caminhos_arquivos: Iterable[str | Path]) -> pd.DataFrame:
    caminhos = list(caminhos_arquivos)
    if not caminhos:
        raise ValueError("Informe ao menos um arquivo CSV para ingestao.")

    dataframes = [ler_csv_produtos(caminho) for caminho in caminhos]
    return pd.concat(dataframes, ignore_index=True)
