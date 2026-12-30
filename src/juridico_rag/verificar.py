"""Checa a qualidade de cada PDF antes de ele entrar no RAG."""

import re
from pathlib import Path

from pypdf import PageObject, PdfReader

# Começo de cláusula: "5.1. Texto", "10.1.1 Texto" ou "CLÁUSULA QUINTA".
INICIO_CLAUSULA = re.compile(r"^(\d{1,2}(\.\d{1,2})+\.?\s+[^\d\s]|cláusula\s)", re.IGNORECASE)

# Limites escolhidos olhando os 21 contratos desta base.
MIN_LETRAS_POR_PAGINA = 200
MAX_FRASES_CORTADAS = 0.4
PIXELS_IMAGEM_GRANDE = 1_000_000


def tem_imagem_grande(pagina: PageObject) -> bool:
    objetos = pagina.get("/Resources", {}).get("/XObject", {})
    for referencia in objetos.values():
        objeto = referencia.get_object()
        if objeto.get("/Subtype") == "/Image":
            if objeto["/Width"] * objeto["/Height"] > PIXELS_IMAGEM_GRANDE:
                return True
    return False


def fracao_cortada(textos: list[str]) -> float:
    """Das linhas logo antes de uma nova cláusula, quantas param sem pontuação?"""
    linhas = [l.strip() for texto in textos for l in texto.splitlines() if l.strip()]
    finais = [
        atual
        for atual, proxima in zip(linhas, linhas[1:])
        if INICIO_CLAUSULA.match(proxima) and len(atual) > 60 and not atual.isupper()
    ]
    if len(finais) < 10:  # poucos exemplos para concluir algo
        return 0.0
    return sum(f[-1] not in ".;:,!?)”\"" for f in finais) / len(finais)


def classificar(caminho: Path) -> tuple[str, int]:
    """Devolve o diagnóstico do PDF e o número de páginas."""
    paginas = PdfReader(caminho).pages
    textos = [pagina.extract_text().strip() for pagina in paginas]

    vazias = sum(len(texto) < MIN_LETRAS_POR_PAGINA for texto in textos)
    if vazias > len(textos) / 2:
        return "ESCANEADO: sem texto, precisa de OCR", len(textos)
    if fracao_cortada(textos) > MAX_FRASES_CORTADAS:
        return "CORTADO: frases sem final", len(textos)
    if all(tem_imagem_grande(pagina) for pagina in paginas):
        return "REVISAR: pode ser scanner com OCR ruim", len(textos)
    return "ok", len(textos)


if __name__ == "__main__":
    for caminho in sorted(Path("data/raw").glob("*.pdf")):
        diagnostico, total = classificar(caminho)
        print(f"{caminho.name:36} {total:3} pág.  {diagnostico}")
