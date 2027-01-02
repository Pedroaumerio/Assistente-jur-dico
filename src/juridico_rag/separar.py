"""Divide uma pergunta com vários assuntos, para cada um ter a sua própria busca."""

import json

from juridico_rag.buscar import buscar
from juridico_rag.modelo import perguntar_ao_modelo

MAX_PARTES = 3
POR_ASSUNTO = 3  # trechos lidos de cada assunto, quando a pergunta é dividida

SEPARACAO = """Você prepara perguntas sobre contratos de locação para uma busca.
Se a pergunta pede duas ou mais informações diferentes, escreva uma pergunta para cada informação.
Se pede uma informação só, devolva a pergunta original, sem mudar nada.

Regras:
- Cada pergunta precisa fazer sentido sozinha: repita o assunto e a situação, sem "ele" ou "isso".
- Use as palavras da pergunta original. Não responda e não acrescente assuntos.
- Uma condição ("se atrasar", "quando vender") não é outra pergunta: ela fica junto do que foi perguntado.

Exemplos:
"Quem paga a pintura e quem paga o seguro?" -> ["Quem paga a pintura?", "Quem paga o seguro?"]
"Se o inquilino sair antes, precisa pagar multa?" -> ["Se o inquilino sair antes, precisa pagar multa?"]"""

LISTA = {
    "type": "object",
    "properties": {"perguntas": {"type": "array", "items": {"type": "string"}}},
    "required": ["perguntas"],
}


def separar(pergunta: str) -> list[str]:
    """Devolve a pergunta original sozinha, ou uma pergunta por assunto."""
    partes = json.loads(perguntar_ao_modelo(SEPARACAO, pergunta, LISTA))["perguntas"]
    partes = [p.strip() for p in partes if p.strip()][:MAX_PARTES]
    # Com um assunto só, vale o texto da pessoa, e não uma versão reescrita pelo modelo.
    return partes if len(partes) > 1 else [pergunta]


def juntar(listas: list[list[dict]], quantos: int) -> list[dict]:
    """Um trecho de cada busca por vez, sem repetir, para nenhum assunto ficar de fora."""
    juntos, vistos = [], set()
    for posicao in range(max(map(len, listas))):
        for lista in listas:
            if posicao < len(lista) and (t := lista[posicao])["texto"] not in vistos:
                vistos.add(t["texto"])
                juntos.append(t)
    return juntos[:quantos]


def buscar_por_assunto(pergunta: str, quantos: int = 5, contrato: str | None = None) -> list[dict]:
    """Pergunta simples: uma busca normal. Pergunta com vários assuntos: uma busca para cada um."""
    partes = separar(pergunta)
    if len(partes) == 1:
        return buscar(pergunta, quantos, contrato)
    return juntar([buscar(p, quantos, contrato) for p in partes], POR_ASSUNTO * len(partes))
