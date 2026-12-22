from __future__ import annotations

import re
from typing import Mapping

import pandas as pd
from rapidfuzz import fuzz

STOPWORDS_PALAVRA_CHAVE = {
    "DE",
    "DA",
    "DO",
    "DAS",
    "DOS",
    "PARA",
    "COM",
    "SEM",
    "E",
}

PRIORIDADE_TIPO_REFERENCIA = {
    "identica": 5,
    "mesma_composicao": 4,
    "truncada": 3,
    "aproximada_alta": 2,
    "aproximada_media": 1,
    "sem_match": 0,
    "sem_referencia": 0,
}


def _texto_ou_none(valor: object) -> str | None:
    if valor is None or pd.isna(valor):
        return None
    texto = str(valor).strip()
    if not texto or texto.upper() == "NAN":
        return None
    return texto


def _normalizar_texto_base(valor: object) -> str | None:
    texto = _texto_ou_none(valor)
    if texto is None:
        return None
    return " ".join(texto.upper().split())


def limpar_referencia(referencia: object) -> str | None:
    texto = _texto_ou_none(referencia)
    if texto is None:
        return None

    limpa = re.sub(r"[^A-Z0-9]", "", texto.upper())
    return limpa or None


def _tem_letras_e_numeros(texto: str) -> bool:
    tem_letra = any(caractere.isalpha() for caractere in texto)
    tem_numero = any(caractere.isdigit() for caractere in texto)
    return tem_letra and tem_numero


def pontuar_referencia(ref_a: object, ref_b: object) -> tuple[int, str, float]:
    """
    Regras mutuamente exclusivas da secao 16.4.
    Apenas a primeira regra aplicavel pontua.
    """
    a = limpar_referencia(ref_a)
    b = limpar_referencia(ref_b)

    if not a or not b:
        return 0, "sem_referencia", 0.0

    if a == b:
        return 45, "identica", 100.0

    if _tem_letras_e_numeros(a) and _tem_letras_e_numeros(b) and sorted(a) == sorted(b):
        return 35, "mesma_composicao", float(fuzz.ratio(a, b))

    menor, maior = (a, b) if len(a) <= len(b) else (b, a)
    if maior.startswith(menor):
        return 30, "truncada", float(fuzz.ratio(a, b))

    similaridade = float(fuzz.ratio(a, b))
    if similaridade >= 90:
        return 20, "aproximada_alta", similaridade
    if similaridade >= 80:
        return 10, "aproximada_media", similaridade
    return 0, "sem_match", similaridade


def _lista_referencias(produto: Mapping[str, object]) -> list[str]:
    referencias: list[str] = []

    principal = limpar_referencia(produto.get("ref_principal"))
    if principal:
        referencias.append(principal)

    secundarias = produto.get("refs_secundarias")
    if isinstance(secundarias, list):
        for referencia in secundarias:
            ref = limpar_referencia(referencia)
            if ref:
                referencias.append(ref)
    elif secundarias is not None and not pd.isna(secundarias):
        ref = limpar_referencia(secundarias)
        if ref:
            referencias.append(ref)

    # Preserva ordem e remove duplicatas.
    return list(dict.fromkeys(referencias))


def pontuar_referencias_produtos(
    produto_a: Mapping[str, object],
    produto_b: Mapping[str, object],
) -> tuple[int, str, float, str | None, str | None]:
    refs_a = _lista_referencias(produto_a)
    refs_b = _lista_referencias(produto_b)

    if not refs_a or not refs_b:
        return 0, "sem_referencia", 0.0, None, None

    melhor: tuple[int, str, float, str | None, str | None] = (0, "sem_match", 0.0, None, None)
    for ref_a in refs_a:
        for ref_b in refs_b:
            pontos, tipo, similaridade = pontuar_referencia(ref_a, ref_b)
            atual = (pontos, tipo, similaridade, ref_a, ref_b)
            prioridade_atual = PRIORIDADE_TIPO_REFERENCIA.get(tipo, -1)
            prioridade_melhor = PRIORIDADE_TIPO_REFERENCIA.get(melhor[1], -1)

            if pontos > melhor[0]:
                melhor = atual
            elif pontos == melhor[0] and prioridade_atual > prioridade_melhor:
                melhor = atual
            elif pontos == melhor[0] and prioridade_atual == prioridade_melhor and similaridade > melhor[2]:
                melhor = atual

    return melhor


def pontuar_nome(nome_a: object, nome_b: object) -> tuple[int, float]:
    a = _normalizar_texto_base(nome_a)
    b = _normalizar_texto_base(nome_b)
    if not a or not b:
        return 0, 0.0

    similaridade = float(fuzz.ratio(a, b))
    if similaridade >= 90:
        return 20, similaridade
    if similaridade >= 80:
        return 15, similaridade
    if similaridade >= 70:
        return 8, similaridade
    return 0, similaridade


def extrair_palavra_chave_principal(nome: object) -> str | None:
    texto = _normalizar_texto_base(nome)
    if not texto:
        return None

    for token in texto.split(" "):
        if token in STOPWORDS_PALAVRA_CHAVE:
            continue
        if token.isdigit():
            continue
        return token
    return None


def _igualdade_texto(valor_a: object, valor_b: object) -> bool:
    a = _normalizar_texto_base(valor_a)
    b = _normalizar_texto_base(valor_b)
    return bool(a and b and a == b)


def pontuar_contexto(produto_a: Mapping[str, object], produto_b: Mapping[str, object]) -> tuple[int, list[str]]:
    pontos = 0
    justificativas: list[str] = []

    if _igualdade_texto(produto_a.get("categoria"), produto_b.get("categoria")):
        pontos += 10
        justificativas.append("mesma categoria (+10)")

    if _igualdade_texto(produto_a.get("marca"), produto_b.get("marca")):
        pontos += 5
        justificativas.append("mesma marca (+5)")

    if _igualdade_texto(produto_a.get("genero"), produto_b.get("genero")):
        pontos += 10
        justificativas.append("mesma aplicacao/modelo (+10)")

    palavra_a = extrair_palavra_chave_principal(produto_a.get("nome"))
    palavra_b = extrair_palavra_chave_principal(produto_b.get("nome"))
    if palavra_a and palavra_b and palavra_a == palavra_b:
        pontos += 5
        justificativas.append("palavra-chave funcional compativel (+5)")

    return pontos, justificativas


def classificar_score(score_final: int) -> str:
    if score_final >= 85:
        return "Alta suspeita"
    if score_final >= 70:
        return "Suspeita forte"
    if score_final >= 50:
        return "Suspeita moderada"
    if score_final >= 40:
        return "Baixa prioridade"
    return "Abaixo do corte"


def calcular_estoque_fragmentado(
    codigo_a: object,
    estoque_a: object,
    codigo_b: object,
    estoque_b: object,
) -> bool:
    if codigo_a is None or codigo_b is None or codigo_a == codigo_b:
        return False

    try:
        a = float(estoque_a)
        b = float(estoque_b)
    except (TypeError, ValueError):
        return False

    return (a > 0 and b < 0) or (a < 0 and b > 0)


def avaliar_par(produto_a: Mapping[str, object], produto_b: Mapping[str, object]) -> dict[str, object]:
    pontos_ref, tipo_ref, sim_ref, ref_a_usada, ref_b_usada = pontuar_referencias_produtos(produto_a, produto_b)
    pontos_nome, sim_nome = pontuar_nome(produto_a.get("nome"), produto_b.get("nome"))
    pontos_contexto, justificativas_contexto = pontuar_contexto(produto_a, produto_b)

    score_final = min(100, pontos_ref + pontos_nome + pontos_contexto)

    justificativas: list[str] = []
    if pontos_ref > 0:
        justificativas.append(
            f"referencia {tipo_ref} (+{pontos_ref}) [{ref_a_usada} x {ref_b_usada}]"
        )
    elif tipo_ref == "sem_referencia":
        justificativas.append("sem referencia comparavel")

    if pontos_nome > 0:
        justificativas.append(f"similaridade de nome {sim_nome:.1f}% (+{pontos_nome})")

    justificativas.extend(justificativas_contexto)

    return {
        "score_final": score_final,
        "classificacao": classificar_score(score_final),
        "justificativa": "; ".join(justificativas) if justificativas else "sem evidencias relevantes",
        "tipo_match_referencia": tipo_ref,
        "similaridade_referencia": sim_ref,
        "similaridade_nome": sim_nome,
    }
