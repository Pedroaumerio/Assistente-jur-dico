"""Avaliação: roda a prova (gold.jsonl) e mede a busca e a resposta separadamente."""

import argparse
import json
import re
import time
from collections.abc import Callable
from pathlib import Path

from juridico_rag.buscar import buscar
from juridico_rag.chunking import por_tamanho
from juridico_rag.indexar import indexar
from juridico_rag.responder import NAO_ENCONTREI, responder
from juridico_rag.separar import buscar_por_assunto

GOLD = Path("data/gold.jsonl")
RESPOSTAS = Path("data/avaliacao/respostas.jsonl")
COLECAO_TAMANHO = "contratos_por_tamanho"  # só para comparar os dois cortes
QUANTOS = 5


def ler_jsonl(caminho: Path) -> list[dict]:
    return [json.loads(l) for l in caminho.read_text(encoding="utf-8").splitlines()]


def normal(texto: str) -> str:
    return re.sub(r"\s+", " ", texto)


def posicao_da_fonte(fonte: dict, trechos: list[dict]) -> int | None:
    """Em que lugar (1 = primeiro) veio o trecho que contém a frase do gabarito."""
    for posicao, trecho in enumerate(trechos, start=1):
        if normal(fonte["trecho"]) in normal(trecho["texto"]):
            return posicao
    return None


def posicao_completa(item: dict, trechos: list[dict]) -> int | None:
    """Quantos trechos foi preciso ler para ter TODAS as fontes da pergunta."""
    posicoes = [posicao_da_fonte(fonte, trechos) for fonte in item["fontes"]]
    return None if None in posicoes else max(posicoes)


def avaliar_busca(gold: list[dict], nome: str, procurar: Callable[[str, str], list[dict]]) -> None:
    # Pergunta sem resposta no contrato não tem trecho certo para achar.
    itens = [item for item in gold if item["fontes"]]
    posicoes, letras = {}, 0
    for item in itens:
        trechos = procurar(item["pergunta"], item["contrato"])
        posicoes[item["id"]] = posicao_completa(item, trechos)
        letras += sum(len(t["texto"]) for t in trechos)

    print(f"\n{nome} ({len(itens)} perguntas com resposta)")
    for limite in (1, 3, 5):
        acertos = sum(p is not None and p <= limite for p in posicoes.values())
        print(f"  tudo nos {limite} primeiros: {acertos}/{len(itens)} ({acertos / len(itens):.0%})")
    lidos = sum(p is not None for p in posicoes.values())
    print(f"  tudo nos trechos lidos: {lidos}/{len(itens)} ({lidos / len(itens):.0%})")
    print(f"  letras lidas por pergunta: {letras / len(itens):.0f}")
    print(f"  posições: {posicoes}")


def avaliar_resposta(gold: list[dict]) -> None:
    """Gera as respostas. Quem diz se estão certas é uma pessoa, no campo 'certo': sim, metade ou nao."""
    antigas = {r["id"]: r for r in ler_jsonl(RESPOSTAS)} if RESPOSTAS.exists() else {}
    linhas = []
    for item in gold:
        inicio = time.perf_counter()
        r = responder(item["pergunta"], item["contrato"], QUANTOS)
        antiga = antigas.get(item["id"], {})
        linhas.append({
            "id": item["id"],
            "pergunta": item["pergunta"],
            "gabarito": item["resposta"],
            "resposta": r["resposta"],
            # O primeiro rascunho, quando ele foi barrado ou corrigido.
            "rascunho": r["rascunho"] if r["rascunho"] != r["resposta"] else None,
            "recusou": NAO_ENCONTREI in r["resposta"],
            "busca_achou": posicao_completa(item, r["trechos"]) is not None if item["fontes"] else None,
            "citou_certo": posicao_completa(item, [t for _, t in r["fontes"]]) is not None
            if item["fontes"]
            else None,
            "segundos": round(time.perf_counter() - inicio),
            # Resposta igual à da última vez: a correção feita à mão continua valendo.
            "certo": antiga.get("certo") if antiga.get("resposta") == r["resposta"] else None,
        })
        print(f"[{item['id']}] {linhas[-1]['segundos']} s", flush=True)

    RESPOSTAS.parent.mkdir(parents=True, exist_ok=True)
    # Quem não rodou agora continua no arquivo com a resposta que já tinha.
    todas = {**antigas, **{l["id"]: l for l in linhas}}
    RESPOSTAS.write_text(
        "".join(json.dumps(todas[i], ensure_ascii=False) + "\n" for i in sorted(todas)),
        encoding="utf-8",
    )

    com = [l for l in linhas if l["gabarito"] is not None]
    sem = [l for l in linhas if l["gabarito"] is None]
    print(f"\nSem resposta no contrato e recusou: {sum(l['recusou'] for l in sem)}/{len(sem)}")
    print(f"Com resposta e recusou sem precisar: {sum(l['recusou'] for l in com)}/{len(com)}")
    print(f"Com resposta e citou todas as fontes certas: {sum(l['citou_certo'] for l in com)}/{len(com)}")
    print(f"Respostas para corrigir: {RESPOSTAS}")


def mostrar_nota(desde: int) -> None:
    """Resume a correção feita à mão."""
    respostas = [r for r in ler_jsonl(RESPOSTAS) if r["id"] >= desde]
    for valor in ("sim", "metade", "nao", None):
        ids = [r["id"] for r in respostas if r["certo"] == valor]
        print(f"{valor or 'sem correção'}: {len(ids)}/{len(respostas)} {ids}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("parte", choices=["busca", "resposta", "nota"])
    parser.add_argument("--desde", type=int, default=1, help="só as perguntas a partir deste id")
    args = parser.parse_args()

    gold = [item for item in ler_jsonl(GOLD) if item["id"] >= args.desde]
    if args.parte == "busca":
        indexar()
        indexar(COLECAO_TAMANHO, por_tamanho)
        avaliar_busca(gold, "por tamanho", lambda p, c: buscar(p, QUANTOS, c, COLECAO_TAMANHO))
        avaliar_busca(gold, "por cláusula", lambda p, c: buscar(p, QUANTOS, c))
        avaliar_busca(gold, "por cláusula, dividindo a pergunta", lambda p, c: buscar_por_assunto(p, QUANTOS, c))
    elif args.parte == "resposta":
        avaliar_resposta(gold)
    else:
        mostrar_nota(args.desde)
