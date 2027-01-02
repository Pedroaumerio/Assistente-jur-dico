"""Parte da lei: o modelo só escolhe os trechos, e o código copia o texto exato.

Ao explicar um artigo com outras palavras, o Qwen3 perdia condições ("desde que autorizadas").
"""

import json

from juridico_rag.modelo import perguntar_ao_modelo

MAX_LINHAS = 4

ESCOLHA = """Você escolhe quais linhas da lei respondem a uma pergunta sobre locação ou contratos públicos.
Nestes contratos, o órgão público é o LOCATÁRIO (inquilino) e o dono do imóvel é o LOCADOR.
Cada linha tem um código, como L2.1.
A lei usa termos jurídicos e a pergunta usa palavras do dia a dia: compare o sentido.
Devolva só os códigos das linhas que tratam diretamente do que foi perguntado, da mais importante para a
menos importante, no máximo quatro. Se nenhuma tratar, devolva a lista vazia."""


def lista_de(codigos: list[str]) -> dict:
    """Formato da resposta: só aceita códigos que existem, e no máximo MAX_LINHAS."""
    linhas = {"type": "array", "items": {"type": "string", "enum": codigos}, "maxItems": MAX_LINHAS}
    return {"type": "object", "properties": {"linhas": linhas}, "required": ["linhas"]}


def numerar(trechos: list[dict]) -> dict[str, tuple[int, int]]:
    """Dá um código a cada linha de cada trecho: L1.1, L1.2, L2.1..."""
    return {
        f"L{t}.{n}": (t, n)
        for t, trecho in enumerate(trechos, start=1)
        for n, _ in enumerate(linhas_do(trecho), start=1)
    }


def linhas_do(trecho: dict) -> list[str]:
    return [l for l in trecho["texto"].splitlines()[1:] if l != "[...]"]  # a 1ª linha é só o assunto


def escolher_linhas(pergunta: str, trechos: list[dict]) -> list[tuple[int, int]]:
    codigos = numerar(trechos)
    blocos = [
        f"{trecho['titulo']}\n"
        + "\n".join(f"[L{t}.{n}] {linha}" for n, linha in enumerate(linhas_do(trecho), start=1))
        for t, trecho in enumerate(trechos, start=1)
    ]
    mensagem = "\n\n".join(blocos) + f"\n\nPERGUNTA: {pergunta}"
    escolhidas = json.loads(perguntar_ao_modelo(ESCOLHA, mensagem, lista_de(list(codigos))))["linhas"]
    return [codigos[c] for c in dict.fromkeys(escolhidas)]


def citar(trechos: list[dict], escolhidas: list[tuple[int, int]]) -> tuple[str, list[tuple[str, dict]]]:
    """Monta a citação literal. Parágrafo ou inciso vem junto com o começo do artigo."""
    partes, fontes = [], []
    for t in dict.fromkeys(t for t, _ in escolhidas):
        trecho, linhas = trechos[t - 1], linhas_do(trechos[t - 1])
        numeros = sorted({1} | {n for tt, n in escolhidas if tt == t})
        texto = "\n".join(linhas[n - 1] for n in numeros)
        partes.append(f"{trecho['titulo'].split(' - ')[0]} [L{t}]:\n{texto}")
        fontes.append((f"L{t}", trecho))
    return "\n\n".join(partes), fontes
