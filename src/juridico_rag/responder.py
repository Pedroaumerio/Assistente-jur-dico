"""RAG completo: busca os trechos, pede uma resposta com a fonte e confere se ela está no contrato."""

import argparse
import json
import re

import ollama

from juridico_rag.buscar import buscar
from juridico_rag.numeros import numeros_sem_origem

MODELO = "qwen3:8b"
NAO_ENCONTREI = "Não encontrei essa informação nos contratos."

INSTRUCOES = f"""Você responde perguntas sobre contratos de locação, em português simples.

Regras:
1. Use somente os trechos numerados que receber. Não use conhecimento próprio.
2. Depois de cada afirmação, coloque o número do trecho de onde ela saiu, assim: [1].
3. Os trechos podem ser de contratos diferentes. Diga de qual órgão é cada informação e não misture.
4. O contrato usa termos jurídicos e a pergunta usa palavras do dia a dia. Compare o sentido, não as
   palavras. Uma regra que proíbe, dispensa ou renuncia a algo também responde: a resposta é "não".
   Só se nenhum trecho tratar do que foi perguntado, escreva apenas: {NAO_ENCONTREI}
5. Seja curto, mas não responda só sim ou não: diga o que o contrato prevê, com prazos e condições."""

CONFERENCIA = """Você confere respostas sobre contratos de locação. Recebe uma pergunta, uma resposta e os
trechos do contrato que ela citou. Preencha, nesta ordem:
- assunto_pergunta: o assunto exato da pergunta, em poucas palavras.
- assunto_trecho: o assunto de que o trecho trata, em poucas palavras.
- mesmo_assunto: true se o trecho trata do assunto da pergunta, mesmo com termos jurídicos
  (benfeitorias = reformas; indenização = receber dinheiro de volta; reaver = pedir de volta;
  locador = dono; locatário = inquilino ou órgão público).
  false se a resposta só foi deduzida de uma regra sobre outro assunto.
- sustentada: true se o que a resposta afirma está escrito no trecho. false se ela supõe ou interpreta."""

# Obriga o modelo a devolver exatamente estes campos. Os assuntos vêm antes do veredito
# para ele comparar os dois antes de decidir.
FICHA = {
    "type": "object",
    "properties": {
        "assunto_pergunta": {"type": "string"},
        "assunto_trecho": {"type": "string"},
        "mesmo_assunto": {"type": "boolean"},
        "sustentada": {"type": "boolean"},
    },
    "required": ["assunto_pergunta", "assunto_trecho", "mesmo_assunto", "sustentada"],
}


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


def perguntar_ao_modelo(instrucoes: str, mensagem: str, formato: dict | None = None) -> str:
    return ollama.chat(
        model=MODELO,
        messages=[
            {"role": "system", "content": instrucoes},
            {"role": "user", "content": mensagem},
        ],
        think=False,
        format=formato,
        # temperature 0: menos criatividade. num_ctx: espaço para caberem os trechos.
        options={"temperature": 0, "num_ctx": 8192},
    ).message.content.strip()


def conferir(pergunta: str, resposta: str, fontes: list[tuple[int, dict]]) -> bool:
    """Segunda leitura: o trecho citado diz mesmo isso?"""
    if not fontes:
        return False  # sem fonte não há o que conferir
    trechos = "\n\n".join(f"[{n}] {t['texto']}" for n, t in fontes)
    mensagem = f"PERGUNTA: {pergunta}\n\nRESPOSTA: {resposta}\n\nTRECHOS CITADOS:\n\n{trechos}"
    ficha = json.loads(perguntar_ao_modelo(CONFERENCIA, mensagem, FICHA))
    return ficha["mesmo_assunto"] and ficha["sustentada"]


def numeros_inventados(pergunta: str, resposta: str, fontes: list[tuple[int, dict]]) -> list[str]:
    return numeros_sem_origem(resposta, pergunta, [t["texto"] for _, t in fontes])


def pedir_correcao(prompt: str, resposta: str, errados: list[str]) -> str:
    """Devolve a resposta ao modelo, dizendo quais números não estão no contrato."""
    aviso = (
        f"{prompt}\n\nSUA RESPOSTA ANTERIOR: {resposta}\n\n"
        f"ERRO: estes números não estão nos trechos que você citou: {'; '.join(errados)}.\n"
        "Escreva a resposta de novo, só com números que estão nos trechos citados. Não comente o erro."
    )
    return perguntar_ao_modelo(INSTRUCOES, aviso)


def responder(pergunta: str, contrato: str | None = None, quantos: int = 5) -> dict:
    trechos = buscar(pergunta, quantos, contrato)
    prompt = montar_prompt(pergunta, trechos)
    rascunho = resposta = perguntar_ao_modelo(INSTRUCOES, prompt)
    fontes = fontes_citadas(resposta, trechos)

    # Número inventado: uma chance de corrigir. Se continuar, a resposta é barrada.
    errados = numeros_inventados(pergunta, resposta, fontes)
    if errados:
        resposta = pedir_correcao(prompt, resposta, errados)
        fontes = fontes_citadas(resposta, trechos)
        errados = numeros_inventados(pergunta, resposta, fontes)

    # Se ele mesmo disse que não achou, não há o que conferir.
    if NAO_ENCONTREI in resposta or errados or not conferir(pergunta, resposta, fontes):
        return {"resposta": NAO_ENCONTREI, "fontes": [], "trechos": trechos, "rascunho": rascunho}
    return {"resposta": resposta, "fontes": fontes, "trechos": trechos, "rascunho": rascunho}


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
