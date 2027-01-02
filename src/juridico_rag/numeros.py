"""Confere, sem IA, se cada número da resposta está mesmo no trecho citado."""

import re
from decimal import Decimal

NUMERO = r"\d+(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?"

UNIDADES = "dois três quatro cinco seis sete oito nove".split()
DE_10_A_19 = "dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove".split()
DEZENAS = "vinte trinta quarenta cinquenta sessenta setenta oitenta noventa".split()

# "um" fica de fora porque quase sempre é artigo ("um imóvel").
POR_EXTENSO = {
    **{palavra: n for n, palavra in enumerate(UNIDADES, start=2)},
    "duas": 2,
    **{palavra: n for n, palavra in enumerate(DE_10_A_19, start=10)},
}
for dezena, palavra in enumerate(DEZENAS, start=2):
    POR_EXTENSO[palavra] = dezena * 10
    POR_EXTENSO[f"{palavra} e um"] = POR_EXTENSO[f"{palavra} e uma"] = dezena * 10 + 1
    POR_EXTENSO[f"{palavra} e duas"] = dezena * 10 + 2
    for n, unidade in enumerate(UNIDADES, start=2):
        POR_EXTENSO[f"{palavra} e {unidade}"] = dezena * 10 + n

# Do maior para o menor, para "sessenta e dois" não virar 60 e 2.
EXTENSO = re.compile(r"\b(" + "|".join(sorted(POR_EXTENSO, key=len, reverse=True)) + r")\b")


def valor(numero: str) -> Decimal:
    """Deixa a escrita igual: "03" vira 3 e "1.280,00" vira 1280."""
    return Decimal(numero.replace(".", "").replace(",", "."))


def numeros(texto: str) -> set[Decimal]:
    return {valor(n) for n in re.findall(NUMERO, texto)}


def numeros_por_extenso(texto: str) -> set[Decimal]:
    texto = re.sub(r"\s+", " ", texto.lower())
    return {Decimal(POR_EXTENSO[p]) for p in EXTENSO.findall(texto)}


def contas_certas(resposta: str, conhecidos: set[Decimal]) -> set[Decimal]:
    """Resultados de multiplicações escritas na resposta, se a conta fecha e usa números do contrato."""
    conta = rf"({NUMERO})[^\d=.]*?\s[x×*]\s[^\d=]*?({NUMERO})[^\d=]*=[^\d=]*({NUMERO})"
    certas = set()
    for a, b, total in re.findall(conta, resposta):
        if {valor(a), valor(b)} <= conhecidos and valor(a) * valor(b) == valor(total):
            certas.add(valor(total))
    return certas


def numeros_sem_origem(resposta: str, pergunta: str, trechos: list[str]) -> list[str]:
    """Números da resposta que não estão nos trechos, nem na pergunta, nem saem de uma conta certa."""
    resposta = re.sub(r"\[L?\d[L\d.,\s]*\]", "", resposta)  # [1] é citação, não número do contrato
    fonte = "\n".join([pergunta, *trechos])
    conhecidos = numeros(fonte) | numeros_por_extenso(fonte)
    conhecidos |= contas_certas(resposta, conhecidos)
    # Prazo em meses no contrato pode aparecer em anos na resposta (60 meses = 5 anos).
    anos = {valor(n) for n in re.findall(rf"({NUMERO})\s+anos?\b", resposta)}
    conhecidos |= {a for a in anos if a * 12 in conhecidos}

    escritos = dict.fromkeys(re.findall(NUMERO, resposta))  # sem repetir e na ordem do texto
    return [n for n in escritos if valor(n) not in conhecidos]
