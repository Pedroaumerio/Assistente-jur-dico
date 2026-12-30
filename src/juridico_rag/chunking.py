"""Chunking: corta o texto de um contrato em pedaços que cabem na busca."""

import re
from collections import Counter
from pathlib import Path

from juridico_rag.ingestao import ler_pdf

TAMANHO_MAXIMO = 1500  # letras por pedaço

# "CLÁUSULA QUINTA – DO PREÇO", "5. CLÁUSULA QUINTA: ...", "CLAÚSULA 5ª - ..."
# Só maiúsculas: "Cláusula Nona deste instrumento" é menção, não título.
TITULO_CLAUSULA = re.compile(r"^(?:\d{1,2}[\s.–-]+)?CL[AÁ][UÚ]SULA\s+(.+)")

# "5 – DOS IMPOSTOS": número, separador e pelo menos duas palavras em maiúsculas.
TITULO_NUMERADO = re.compile(r"^(\d{1,2})\s*[.–-]\s*([A-ZÀ-Ú]{2,}\s+[A-ZÀ-Ú]{2,}.*)")

# Começo de subitem: "5.1", "a)", "IV -", "3.", "Subcláusula primeira".
SUBITEM = re.compile(
    r"^(\d{1,2}(\.\d{1,2})+\.?\s|\d{1,2}\s?[.–-]\s|[a-z]\)|[IVX]+\s?[.–-]\s|subcláusula\s)",
    re.IGNORECASE,
)

ORDINAIS = {
    "PRIMEIRA": 1, "SEGUNDA": 2, "TERCEIRA": 3, "QUARTA": 4, "QUINTA": 5,
    "SEXTA": 6, "SÉTIMA": 7, "OITAVA": 8, "NONA": 9, "DÉCIMA": 10, "VIGÉSIMA": 20,
    "NOVA": 9,  # erro de digitação real no contrato de Santo Antônio de Jesus
}  # fmt: skip


def numero_da_clausula(titulo: str) -> int | None:
    """'DÉCIMA QUINTA – DO FORO' vira 15; '3ª – DO PRAZO' vira 3."""
    if digitos := re.match(r"\d{1,2}", titulo):
        return int(digitos.group())
    total = 0
    for palavra in re.findall(r"[A-ZÀ-Ú]+", titulo.upper()):
        if palavra not in ORDINAIS:
            break
        total += ORDINAIS[palavra]
    return total or None


def achar_titulo(linha: str, numero_atual: int) -> int | None:
    """Se a linha abre uma cláusula, devolve o número dela."""
    if titulo := TITULO_CLAUSULA.match(linha):
        return numero_da_clausula(titulo.group(1))
    if titulo := TITULO_NUMERADO.match(linha):
        numero = int(titulo.group(1))
        # Sem a palavra "cláusula" há mais risco de engano: exige a sequência.
        if numero == numero_atual + 1:
            return numero
    return None


def linhas_limpas(paginas: list[dict]) -> list[tuple[int, str]]:
    """Junta (página, linha), sem cabeçalhos e rodapés repetidos."""
    por_pagina = []
    for pagina in paginas:
        linhas = [re.sub(r"\s+", " ", l).strip() for l in pagina["texto"].splitlines()]
        por_pagina.append((pagina["pagina"], [l for l in linhas if l]))

    # Troca números por "#" para "Página 2 de 7" e "Página 3 de 7" contarem juntas.
    def molde(linha: str) -> str:
        return re.sub(r"\d+", "#", linha)

    contagem = Counter(m for _, linhas in por_pagina for m in {molde(l) for l in linhas})
    limite = max(3, len(paginas) * 0.6)
    return [
        (numero, linha)
        for numero, linhas in por_pagina
        for linha in linhas
        if contagem[molde(linha)] < limite
    ]


def montar_chunk(contrato: str, numero: int, titulo: str, linhas: list[tuple[int, str]]) -> dict:
    return {
        "contrato": contrato,
        "clausula": numero,  # 0 = abertura, antes da primeira cláusula
        "titulo": titulo,
        "pagina": linhas[0][0],
        "pagina_fim": linhas[-1][0],
        "texto": "\n".join(linha for _, linha in linhas),
    }


def dividir_longa(linhas: list[tuple[int, str]]) -> list[list[tuple[int, str]]]:
    """Divide uma cláusula grande no começo de um subitem ou, se ele for longo, num ponto final."""
    blocos: list[list[tuple[int, str]]] = [[]]
    for pagina, linha in linhas:
        atual = blocos[-1]
        longo = sum(len(l) for _, l in atual) > TAMANHO_MAXIMO / 2
        if atual and (SUBITEM.match(linha) or (longo and atual[-1][1][-1] in ".;:")):
            blocos.append([])
        blocos[-1].append((pagina, linha))

    partes: list[list[tuple[int, str]]] = [[]]
    for bloco in blocos:
        tamanho = sum(len(l) + 1 for _, l in partes[-1] + bloco)
        if partes[-1] and tamanho > TAMANHO_MAXIMO:
            partes.append([])
        partes[-1].extend(bloco)
    return partes


def por_clausula(contrato: str, paginas: list[dict]) -> list[dict]:
    clausulas = [(0, "ABERTURA", [])]
    for pagina, linha in linhas_limpas(paginas):
        numero = achar_titulo(linha, clausulas[-1][0])
        if numero is not None:
            clausulas.append((numero, linha, []))
        clausulas[-1][2].append((pagina, linha))

    return [
        montar_chunk(contrato, numero, titulo, parte)
        for numero, titulo, linhas in clausulas
        if linhas
        for parte in dividir_longa(linhas)
    ]


def por_tamanho(contrato: str, paginas: list[dict], sobreposicao: int = 200) -> list[dict]:
    """Corte simples, a cada N letras. Serve de comparação para o corte por cláusula."""
    chunks = []
    for pagina in paginas:
        texto = pagina["texto"].strip()
        for inicio in range(0, len(texto), TAMANHO_MAXIMO - sobreposicao):
            chunks.append({
                "contrato": contrato,
                "clausula": None,  # este corte não sabe em que cláusula está
                "titulo": "",
                "pagina": pagina["pagina"],
                "pagina_fim": pagina["pagina"],
                "texto": texto[inicio : inicio + TAMANHO_MAXIMO],
            })
    return chunks


if __name__ == "__main__":
    for caminho in sorted(Path("data/raw").glob("*.pdf")):
        chunks = por_clausula(caminho.name, ler_pdf(caminho))
        numeros = list(dict.fromkeys(c["clausula"] for c in chunks if c["clausula"]))
        em_ordem = numeros == list(range(1, len(numeros) + 1))
        maior = max((len(c["texto"]) for c in chunks), default=0)
        print(
            f"{caminho.name:36} {len(numeros):3} cláusulas {len(chunks):4} pedaços"
            f"  maior: {maior:5}  {'ok' if em_ordem and numeros else f'CONFERIR {numeros}'}"
        )
