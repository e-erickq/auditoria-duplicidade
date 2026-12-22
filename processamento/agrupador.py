from __future__ import annotations

from collections import defaultdict
from itertools import combinations
import json
from pathlib import Path

import pandas as pd

from processamento.score import (
    avaliar_par,
    calcular_estoque_fragmentado,
    extrair_palavra_chave_principal,
)

# Mantemos cat_marca_palavra para bases com marcas reais.
# No ambiente atual do ERP, a regra de negocio fornece marca PADRAO para quase toda a base,
# entao essa chave tende a nao gerar blocos efetivos, mas permanece para evolucao futura dos dados.
MARCAS_GENERICAS = {"PADRAO", "PADRAO", "GENERICA", "SEM MARCA", "NAO INFORMADO", ""}
GENEROS_GENERICOS = {
    "GERAL", "RETENTOR GERAL", "JUNTA GERAL", "PARAFUSO GERAL",
    "FERRAMENTAS GERAL", "ROLAMENTO GERAL", "REPARO GERAL",
    "EMBLEMAS GERAIS", "RETENTOR GM", "ROLAMENTO GERAL",
    "NAO INFORMADO", "PADRAO", "SEM APLICACAO", "",
    "TAMPA GERAL", "TUBO GERAIS", "CABOS GERAIS", "ANEIS GERAIS",
    "ACESSORIOS GERAL", "MANGUEIRAS GERAIS"
}

COLUNAS_RESULTADO = [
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
    "similaridade_referencia",
    "similaridade_nome",
    "tipo_match_referencia",
]


def _caminho_config_padrao() -> Path:
    return Path(__file__).resolve().parents[1] / "config" / "categorias_compativeis.json"


def _texto_normalizado(valor: object) -> str | None:
    if valor is None or pd.isna(valor):
        return None
    texto = " ".join(str(valor).upper().split())
    return texto if texto else None


def carregar_categorias_compativeis(caminho_config: str | Path | None = None) -> dict[str, object]:
    caminho = Path(caminho_config) if caminho_config else _caminho_config_padrao()
    if not caminho.exists():
        raise FileNotFoundError(f"Tabela de compatibilidade nao encontrada: {caminho}")

    with caminho.open("r", encoding="utf-8") as arquivo:
        return json.load(arquivo)


def _categoria_canonica(categoria: object, tabela: dict[str, object]) -> str | None:
    cat = _texto_normalizado(categoria)
    if cat is None:
        return None

    equivalencias = tabela.get("equivalencias", {})
    if not isinstance(equivalencias, dict):
        return cat

    return _texto_normalizado(equivalencias.get(cat, cat))


def categorias_sao_compativeis(categoria_a: object, categoria_b: object, tabela: dict[str, object]) -> bool:
    cat_a = _categoria_canonica(categoria_a, tabela)
    cat_b = _categoria_canonica(categoria_b, tabela)
    if not cat_a or not cat_b:
        return False

    regra_padrao = _texto_normalizado(tabela.get("regra_padrao")) or ""
    compativeis = tabela.get("compativeis", {})
    if not isinstance(compativeis, dict):
        compativeis = {}

    permitidos_a = {
        _texto_normalizado(item)
        for item in compativeis.get(cat_a, [])
        if _texto_normalizado(item)
    }
    permitidos_b = {
        _texto_normalizado(item)
        for item in compativeis.get(cat_b, [])
        if _texto_normalizado(item)
    }

    if cat_b in permitidos_a or cat_a in permitidos_b:
        return True

    if regra_padrao == "MESMA_CATEGORIA" and cat_a == cat_b:
        return True

    return False


def _possui_elemento_comparavel(registro_a: pd.Series, registro_b: pd.Series) -> bool:
    chaves = ["nome", "ref_principal", "categoria", "marca", "genero"]
    for chave in chaves:
        valor_a = _texto_normalizado(registro_a.get(chave))
        valor_b = _texto_normalizado(registro_b.get(chave))
        if valor_a and valor_b:
            return True
    return False


def _palavra_e_echo_da_categoria(palavra: str | None, categoria: str | None) -> bool:
    if not palavra or not categoria:
        return False
    pal = palavra.upper()
    cat = categoria.upper()
    return (
        pal == cat
        or cat.startswith(pal)
        or pal.startswith(cat)
    )


def _chaves_bloqueio(registro: pd.Series) -> list[tuple[str, ...]]:
    categoria = _texto_normalizado(registro.get("categoria"))
    marca = _texto_normalizado(registro.get("marca"))
    genero = _texto_normalizado(registro.get("genero"))
    ref = _texto_normalizado(registro.get("ref_principal"))
    palavra = extrair_palavra_chave_principal(registro.get("nome"))

    chaves: list[tuple[str, ...]] = []
    if categoria and marca and palavra and marca not in MARCAS_GENERICAS:
        chaves.append(("cat_marca_palavra", categoria, marca, palavra))
    if categoria and ref:
        chaves.append(("cat_ref", categoria, ref))
    if (
        categoria and genero and palavra
        and genero not in GENEROS_GENERICOS
        and not _palavra_e_echo_da_categoria(palavra, categoria)
    ):
        chaves.append(("cat_genero_palavra", categoria, genero, palavra))
    return chaves


def _gerar_pares_candidatos(df_produtos: pd.DataFrame) -> set[tuple[int, int]]:
    blocos: dict[tuple[str, ...], list[int]] = defaultdict(list)

    for idx, registro in df_produtos.iterrows():
        for chave in _chaves_bloqueio(registro):
            blocos[chave].append(idx)

    pares: set[tuple[int, int]] = set()
    for indices in blocos.values():
        if len(indices) < 2:
            continue
        for idx_a, idx_b in combinations(sorted(set(indices)), 2):
            pares.add((idx_a, idx_b))

    return pares


def _componentes_conectados(pares: pd.DataFrame) -> dict[object, str]:
    grafo: dict[object, set[object]] = defaultdict(set)
    for _, linha in pares.iterrows():
        codigo_a = linha["codigo_a"]
        codigo_b = linha["codigo_b"]
        grafo[codigo_a].add(codigo_b)
        grafo[codigo_b].add(codigo_a)

    visitados: set[object] = set()
    codigo_para_grupo: dict[object, str] = {}
    contador = 1

    for codigo in sorted(grafo, key=lambda valor: str(valor)):
        if codigo in visitados:
            continue

        pilha = [codigo]
        componente: set[object] = set()
        while pilha:
            atual = pilha.pop()
            if atual in visitados:
                continue
            visitados.add(atual)
            componente.add(atual)
            pilha.extend(grafo[atual] - visitados)

        grupo_id = f"G{contador:03d}"
        for item in componente:
            codigo_para_grupo[item] = grupo_id
        contador += 1

    return codigo_para_grupo


def _estoque_total_por_grupo(df_resultado: pd.DataFrame, df_produtos: pd.DataFrame) -> dict[str, float]:
    estoque_por_codigo = (
        df_produtos[["codigo", "estoque_atual"]]
        .dropna(subset=["codigo"])
        .drop_duplicates(subset=["codigo"], keep="first")
        .set_index("codigo")["estoque_atual"]
        .to_dict()
    )

    grupos: dict[str, set[object]] = defaultdict(set)
    for _, linha in df_resultado.iterrows():
        grupos[linha["grupo_suspeito"]].add(linha["codigo_a"])
        grupos[linha["grupo_suspeito"]].add(linha["codigo_b"])

    totais: dict[str, float] = {}
    for grupo, codigos in grupos.items():
        total = 0.0
        for codigo in codigos:
            valor = estoque_por_codigo.get(codigo)
            try:
                total += float(valor)
            except (TypeError, ValueError):
                continue
        totais[grupo] = total
    return totais


def gerar_suspeitos(
    df_produtos: pd.DataFrame,
    caminho_categorias: str | Path | None = None,
) -> pd.DataFrame:
    tabela_categorias = carregar_categorias_compativeis(caminho_categorias)
    candidatos = _gerar_pares_candidatos(df_produtos)

    linhas_resultado: list[dict[str, object]] = []
    for idx_a, idx_b in sorted(candidatos):
        registro_a = df_produtos.loc[idx_a]
        registro_b = df_produtos.loc[idx_b]

        codigo_a = registro_a.get("codigo")
        codigo_b = registro_b.get("codigo")
        if codigo_a == codigo_b:
            continue

        if not categorias_sao_compativeis(registro_a.get("categoria"), registro_b.get("categoria"), tabela_categorias):
            continue

        if not _possui_elemento_comparavel(registro_a, registro_b):
            continue

        avaliacao = avaliar_par(registro_a, registro_b)
        if int(avaliacao["score_final"]) < 40:
            continue

        estoque_fragmentado = calcular_estoque_fragmentado(
            codigo_a,
            registro_a.get("estoque_atual"),
            codigo_b,
            registro_b.get("estoque_atual"),
        )

        linhas_resultado.append(
            {
                "codigo_a": codigo_a,
                "nome_a": registro_a.get("nome"),
                "ref_a": registro_a.get("ref_principal"),
                "estoque_a": registro_a.get("estoque_atual"),
                "codigo_b": codigo_b,
                "nome_b": registro_b.get("nome"),
                "ref_b": registro_b.get("ref_principal"),
                "estoque_b": registro_b.get("estoque_atual"),
                "score_final": int(avaliacao["score_final"]),
                "classificacao": avaliacao["classificacao"],
                "justificativa": avaliacao["justificativa"],
                "estoque_fragmentado": estoque_fragmentado,
                "status_revisao": "suspeito",
                "similaridade_referencia": float(avaliacao["similaridade_referencia"]),
                "similaridade_nome": float(avaliacao["similaridade_nome"]),
                "tipo_match_referencia": avaliacao["tipo_match_referencia"],
            }
        )

    if not linhas_resultado:
        return pd.DataFrame(columns=COLUNAS_RESULTADO)

    df_resultado = pd.DataFrame(linhas_resultado)
    grupos = _componentes_conectados(df_resultado)
    df_resultado["grupo_suspeito"] = df_resultado["codigo_a"].map(grupos)

    totais = _estoque_total_por_grupo(df_resultado, df_produtos)
    df_resultado["estoque_total_grupo"] = df_resultado["grupo_suspeito"].map(totais)

    df_resultado = df_resultado.sort_values(
        by=[
            "estoque_fragmentado",
            "score_final",
            "similaridade_referencia",
            "similaridade_nome",
        ],
        ascending=[False, False, False, False],
        kind="mergesort",
    ).reset_index(drop=True)

    return df_resultado[COLUNAS_RESULTADO]
