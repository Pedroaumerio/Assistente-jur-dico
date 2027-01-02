"""RAG completo: busca os trechos, pede uma resposta com a fonte e confere se ela está mesmo lá."""

import argparse
import json
import re

from juridico_rag.buscar import buscar
from juridico_rag.citar_lei import citar, escolher_linhas
from juridico_rag.modelo import perguntar_ao_modelo
from juridico_rag.numeros import numeros_sem_origem
from juridico_rag.planejar import buscar_na_lei, onde_procurar, planejar
from juridico_rag.separar import buscar_por_assunto

NAO_ENCONTREI = "Não encontrei essa informação nos contratos."
NAO_ENCONTREI_NA_LEI = "Não encontrei essa informação nas leis consultadas."
AVISO = "Estes são os textos do contrato e da lei. A conclusão jurídica cabe ao advogado."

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


def codigo(numero: int, trecho: dict) -> str:
    """[1] é trecho de contrato e [L1] é trecho de lei, para um nunca ser confundido com o outro."""
    return f"L{numero}" if trecho.get("corpus") == "lei" else str(numero)


def descrever(trecho: dict) -> str:
    if trecho.get("corpus") == "lei":
        return f"{trecho['titulo']} | art. {trecho['artigo']}"
    return f"Órgão: {trecho['orgao']} | {trecho['titulo']} | página {trecho['pagina']}"


def montar_prompt(pergunta: str, trechos: list[dict]) -> str:
    blocos = [
        f"[{codigo(i, t)}] {descrever(t)}\n{t['texto']}"
        for i, t in enumerate(trechos, start=1)
    ]
    return "TRECHOS:\n\n" + "\n\n".join(blocos) + f"\n\nPERGUNTA: {pergunta}"


def citacoes(resposta: str) -> list[str]:
    """Os códigos entre colchetes: "[1, 3] e [L2]" vira 1, 3 e L2."""
    grupos = re.findall(r"\[(L?\d[L\d.,\s]*)\]", resposta)
    return list(dict.fromkeys(c for g in grupos for c in re.split(r"[,\s]+", g) if c))


def fontes_citadas(resposta: str, trechos: list[dict]) -> list[tuple[str, dict]]:
    """Troca cada código da resposta pelo trecho real. Código que não existe é ignorado."""
    citados = citacoes(resposta)
    return [(codigo(n, t), t) for n, t in enumerate(trechos, start=1) if codigo(n, t) in citados]


def conferir(pergunta: str, resposta: str, fontes: list[tuple[str, dict]]) -> bool:
    """Segunda leitura: o trecho citado diz mesmo isso?"""
    if not fontes:
        return False  # sem fonte não há o que conferir
    trechos = "\n\n".join(f"[{n}] {t['texto']}" for n, t in fontes)
    mensagem = f"PERGUNTA: {pergunta}\n\nRESPOSTA: {resposta}\n\nTRECHOS CITADOS:\n\n{trechos}"
    ficha = json.loads(perguntar_ao_modelo(CONFERENCIA, mensagem, FICHA))
    return ficha["mesmo_assunto"] and ficha["sustentada"]


def tirar_sem_fonte(resposta: str, trechos: list[dict]) -> str:
    """Tira as frases em que todas as citações são inventadas. O resto da resposta continua."""
    existentes = {codigo(n, t) for n, t in enumerate(trechos, start=1)}
    frases = re.split(r"(?<=\]\.)\s+|(?<=\.)\s+(?=[A-ZÀ-Ú])|\n+", resposta)
    boas = [f for f in frases if not citacoes(f) or existentes & set(citacoes(f))]
    return resposta if len(boas) == len(frases) else " ".join(boas)


def numeros_inventados(pergunta: str, resposta: str, fontes: list[tuple[str, dict]]) -> list[str]:
    return numeros_sem_origem(resposta, pergunta, [f"{t['titulo']}\n{t['texto']}" for _, t in fontes])


def pedir_correcao(prompt: str, resposta: str, errados: list[str]) -> str:
    """Devolve a resposta ao modelo, dizendo quais números não estão nos trechos."""
    aviso = (
        f"{prompt}\n\nSUA RESPOSTA ANTERIOR: {resposta}\n\n"
        f"ERRO: estes números não estão nos trechos que você citou: {'; '.join(errados)}.\n"
        "Escreva a resposta de novo, só com números que estão nos trechos citados. Não comente o erro."
    )
    return perguntar_ao_modelo(INSTRUCOES, aviso)


def responder_com_contrato(pergunta: str, trechos: list[dict]) -> dict:
    prompt = montar_prompt(pergunta, trechos)
    rascunho = perguntar_ao_modelo(INSTRUCOES, prompt)
    resposta = tirar_sem_fonte(rascunho, trechos)
    fontes = fontes_citadas(resposta, trechos)

    # Número inventado: uma chance de corrigir. Se continuar, a resposta é barrada.
    errados = numeros_inventados(pergunta, resposta, fontes)
    if errados:
        resposta = tirar_sem_fonte(pedir_correcao(prompt, resposta, errados), trechos)
        fontes = fontes_citadas(resposta, trechos)
        errados = numeros_inventados(pergunta, resposta, fontes)

    # Se ele mesmo disse que não achou, não há o que conferir.
    if NAO_ENCONTREI in resposta or errados or not conferir(pergunta, resposta, fontes):
        resposta, fontes = NAO_ENCONTREI, []
    return {"resposta": resposta, "fontes": fontes, "trechos": trechos, "rascunho": rascunho}


def responder_com_lei(pergunta: str, trechos: list[dict]) -> dict:
    """Aqui o modelo não escreve nada: só escolhe as linhas, que são copiadas da lei."""
    texto, fontes = citar(trechos, escolher_linhas(pergunta, trechos))
    resposta = texto
    if not conferir(pergunta, texto, fontes):
        resposta, fontes = NAO_ENCONTREI_NA_LEI, []
    return {"resposta": resposta, "fontes": fontes, "trechos": trechos, "rascunho": texto}


def juntar_respostas(contrato: dict, lei: dict) -> dict:
    """Cada parte foi escrita sem ver a outra, então uma não se mistura com a outra."""
    return {
        "resposta": f"No contrato: {contrato['resposta']}\n\nNa lei: {lei['resposta']}\n\n{AVISO}",
        "fontes": contrato["fontes"] + lei["fontes"],
        "trechos": contrato["trechos"] + lei["trechos"],
        "rascunho": f"No contrato: {contrato['rascunho']}\n\nNa lei: {lei['rascunho']}",
    }


def responder(pergunta: str, contrato: str | None = None, quantos: int = 5) -> dict:
    onde = onde_procurar(pergunta)
    if onde == "contrato":
        return responder_com_contrato(pergunta, buscar_por_assunto(pergunta, quantos, contrato))

    plano = planejar(pergunta)
    if onde == "lei":
        return responder_com_lei(pergunta, buscar_na_lei(pergunta, plano["pergunta_juridica"]))

    # "A multa respeita a lei?" vira uma pergunta para cada lado, sem pedir um parecer ao modelo.
    no_contrato = f"O que o contrato prevê sobre {plano['tema']}?"
    na_lei = f"O que a lei prevê sobre {plano['tema']}?"
    return juntar_respostas(
        responder_com_contrato(no_contrato, buscar(no_contrato, quantos, contrato)),
        responder_com_lei(na_lei, buscar_na_lei(na_lei, plano["pergunta_juridica"])),
    )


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
            print(f"  [{n}] {descrever(t)}")
