"""Ingestão: transforma os PDFs dos contratos em texto."""

import sys
from pathlib import Path

from pypdf import PdfReader


def ler_pdf(caminho: Path) -> list[dict]:
    """Lê um PDF e devolve o texto de cada página, com o número dela."""
    # Todo PDF tem a marca "%PDF" no começo. Sem ela, é outro tipo de arquivo.
    with open(caminho, "rb") as arquivo:
        if b"%PDF" not in arquivo.read(1024):
            raise ValueError(f"{caminho.name} não é um PDF de verdade")

    leitor = PdfReader(caminho)
    paginas = []
    for numero, pagina in enumerate(leitor.pages, start=1):
        paginas.append({"pagina": numero, "texto": pagina.extract_text()})
    return paginas


if __name__ == "__main__":
    paginas = ler_pdf(Path(sys.argv[1]))
    print("Total de páginas:", len(paginas))
    print(paginas[0]["texto"][:1500])
