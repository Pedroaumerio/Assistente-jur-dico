"""Corta as leis por artigo, com o número e o assunto repetidos em cada pedaço."""

import re
from pathlib import Path

from juridico_rag.chunking import TAMANHO_MAXIMO

PASTA = Path("data/leis")
NOMES = {
    "lei_8245_1991.txt": "Lei 8.245/1991 (Lei do Inquilinato)",
    "lei_14133_2021.txt": "Lei 14.133/2021 (Lei de Licitações)",
}

ARTIGO = re.compile(r"^Art\. ?(\d+)(-[A-Z])?")
DIVISAO = re.compile(r"^(TÍTULO|CAPÍTULO|SEÇÃO|SUBSEÇÃO) [IVXL]+$", re.IGNORECASE)
PARAGRAFO = re.compile(r"^(§|Parágrafo único)")
VETADO = re.compile(r"^(Art\. \d+\.|§ \d+º|[IVXL]+ -|[a-z]\)|Parágrafo único\.) \(vetado\)", re.IGNORECASE)

# Avisos do site sobre a história do texto. O "(Vide Decreto...)" fica: ele avisa de valor atualizado.
AVISOS = re.compile(
    r"\((Incluíd|Redação|Regulamento|Vigência|Promulgação)[^()]*\)|\b(Vigência( encerrada)?|Regulamento)(?=$| \(Vide)"
)


def limpar(linha: str) -> str:
    linha = re.sub(r"\s+", " ", linha).strip()
    while (nova := AVISOS.sub("", linha).strip()) != linha:
        linha = nova
    linha = re.sub(r"^((§|Art\.) \d+)o\b", r"\1º", linha)  # "Art. 4o" -> "Art. 4º"
    linha = re.sub(r"(\w) - (se|lhes?|l[oa]s?)\b", r"\1-\2", linha)  # "regula - se" -> "regula-se"
    return re.sub(r"\s+", " ", linha)


def linhas_da_lei(texto: str) -> list[str]:
    # Depois da data e das assinaturas vêm só repetições de trechos que já estão nos artigos.
    corpo = re.split(r"^\s*Brasília, ", texto, maxsplit=1, flags=re.MULTILINE)[0]
    linhas = [limpar(linha) for linha in corpo.splitlines()]
    return [linha for linha in linhas if linha and not VETADO.match(linha)]


def separar_artigos(linhas: list[str]) -> list[dict]:
    artigos, assunto, ultimo = [], "", 0
    i = 0
    while i < len(linhas):
        linha = linhas[i]
        if DIVISAO.match(linha):
            assunto = linhas[i + 1]  # o nome vem na linha de baixo: "SEÇÃO VI" / "Das benfeitorias"
            i += 2
            continue
        if achado := ARTIGO.match(linha):
            numero, letra = int(achado.group(1)), achado.group(2) or ""
            # Uma lei também copia artigos de outras leis. Só vale o que segue a sequência.
            # Artigo vetado foi tirado, então a numeração pode pular alguns.
            if (letra and numero == ultimo) or (not letra and ultimo < numero <= ultimo + 3):
                artigos.append({"artigo": f"{numero}{letra}", "assunto": assunto, "linhas": []})
                ultimo = numero
        if artigos:  # antes do artigo 1º só há o cabeçalho
            artigos[-1]["linhas"].append(linha)
        i += 1
    return artigos


def dividir_artigo(linhas: list[str]) -> list[list[str]]:
    """Artigo grande: corta entre parágrafos e, se um parágrafo for grande, entre os incisos."""
    blocos: list[list[str]] = [[]]
    for linha in linhas:
        cheio = sum(map(len, blocos[-1])) + len(linha) > TAMANHO_MAXIMO
        if blocos[-1] and (PARAGRAFO.match(linha) or cheio):
            blocos.append([])
        blocos[-1].append(linha)

    partes: list[list[str]] = [[]]
    for bloco in blocos:
        if partes[-1] and sum(map(len, partes[-1] + bloco)) > TAMANHO_MAXIMO:
            partes.append([])
        partes[-1].extend(bloco)
    return partes


def por_artigo(arquivo: str, texto: str) -> list[dict]:
    chunks = []
    for artigo in separar_artigos(linhas_da_lei(texto)):
        for n, parte in enumerate(dividir_artigo(artigo["linhas"])):
            # O começo do artigo diz do que ele trata; sem isso, "III - ..." fica solto.
            comeco = [artigo["linhas"][0], "[...]"] if n else []
            chunks.append({
                "corpus": "lei",
                "documento": arquivo,
                "titulo": f"{NOMES[arquivo]} - {artigo['assunto']}",
                "artigo": artigo["artigo"],
                "texto": "\n".join([artigo["assunto"], *comeco, *parte]),
            })
    return chunks


def carregar_leis() -> list[dict]:
    return [c for a in NOMES for c in por_artigo(a, (PASTA / a).read_text(encoding="utf-8"))]


if __name__ == "__main__":
    chunks = carregar_leis()
    for arquivo, nome in NOMES.items():
        desta = [c for c in chunks if c["documento"] == arquivo]
        artigos = {c["artigo"] for c in desta}
        maior = max(len(c["texto"]) for c in desta)
        print(f"{nome}: {len(artigos)} artigos, {len(desta)} pedaços, maior com {maior} letras")
