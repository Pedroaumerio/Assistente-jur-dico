"""RAG completo: busca os trechos e pede ao modelo uma resposta com a fonte."""

import argparse
import re

import ollama

from juridico_rag.buscar import buscar

MODELO = "qwen3:8b"
NAO_ENCONTREI = "Não encontrei essa informação nos contratos."

INSTRUCOES = f"""Você responde perguntas sobre contratos de locação, em português simples.

Regras:
1. Use somente os trechos numerados que receber. Não use conhecimento próprio.
2. Depois de cada afirmação, coloque o número do trecho de onde ela saiu, assim: [1].
3. Os trechos podem ser de contratos diferentes. Diga de qual órgão é cada informação e não misture.
4. Um trecho pode falar de assunto parecido sem responder à pergunta. Se nenhum responder,
   escreva apenas: {NAO_ENCONTREI}
5. Seja curto e direto."""


def montar_prompt(pergunta: str, trechos: list[dict]) -> str:
    blocos = [
        f"[{i}] Órgão: {t['orgao']} | {t['titulo']} | página {t['pagina']}\n{t['texto']}"
        for i, t in enumerate(trechos, start=1)
    ]
    return "TRECHOS:\n\n" + "\n\n".join(blocos) + f"\n\nPERGUNTA: {pergunta}"


def fontes_citadas(resposta: str, trechos: list[dict]) -> list[tuple[int, dict]]:
    """Troca cada [n] da resposta pelo trecho real. Número que não existe é ignorado."""
    grupos = re.findall(r"\[([\d,\s]+)\]", resposta)
    numeros = {int(n) for grupo in grupos for n in re.findall(r"\d+", grupo)}
    return [(n, trechos[n - 1]) for n in sorted(numeros) if 1 <= n <= len(trechos)]


def responder(pergunta: str, contrato: str | None = None, quantos: int = 5) -> dict:
    trechos = buscar(pergunta, quantos, contrato)
    resposta = ollama.chat(
        model=MODELO,
        messages=[
            {"role": "system", "content": INSTRUCOES},
            {"role": "user", "content": montar_prompt(pergunta, trechos)},
        ],
        think=False,
        # temperature 0: menos criatividade. num_ctx: espaço para caberem os trechos.
        options={"temperature": 0, "num_ctx": 8192},
    ).message.content.strip()
    return {"resposta": resposta, "fontes": fontes_citadas(resposta, trechos), "trechos": trechos}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pergunta")
    parser.add_argument("--contrato", help="nome do arquivo, para usar só ele")
    args = parser.parse_args()

    r = responder(args.pergunta, args.contrato)
    print(r["resposta"])
    if r["fontes"]:
        print("\nFontes:")
        for n, t in r["fontes"]:
            print(f"  [{n}] {t['orgao']}, {t['titulo'][:60]}, pág. {t['pagina']}")
