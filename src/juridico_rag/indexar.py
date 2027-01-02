"""Indexação: transforma cada pedaço em números e guarda no banco vetorial."""

import csv
import time
from pathlib import Path

import chromadb
import ollama

from juridico_rag.chunking import por_clausula
from juridico_rag.ingestao import ler_pdf
from juridico_rag.leis import carregar_leis

MODELO = "bge-m3"
PASTA_BANCO = "data/chroma"
COLECAO = "contratos"
COLECAO_LEIS = "leis"  # separada, para um artigo nunca tomar o lugar de uma cláusula
LOTE = 32  # pedaços enviados ao modelo de cada vez

# Contratos que o verificar.py apontou e que, olhando o PDF, ainda não dá para usar.
FORA_DA_BASE = {
    "angra_231_2024.pdf": "escaneado, sem texto",
    "ceara_1356498_2025.pdf": "escaneado, sem texto",
    "guarulhos_000705_2026.pdf": "texto cortado na margem",
    "itabira_81_2026.pdf": "OCR com falhas",
    "paco_lumiar_80_2025.pdf": "OCR com falhas",
    "pocone_58_2025.pdf": "OCR ilegível",
}


def gerar_embeddings(textos: list[str]) -> list[list[float]]:
    """Usado nos contratos e na pergunta: os dois precisam estar no mesmo 'mapa'."""
    return ollama.embed(model=MODELO, input=textos).embeddings


def abrir_banco() -> chromadb.ClientAPI:
    # Sem telemetria: nada sobre o uso do banco sai do computador.
    return chromadb.PersistentClient(
        PASTA_BANCO, settings=chromadb.Settings(anonymized_telemetry=False)
    )


def carregar_chunks(cortar=por_clausula) -> list[dict]:
    with open("data/contratos.csv", encoding="utf-8") as arquivo:
        contratos = [c for c in csv.DictReader(arquivo) if c["arquivo"] not in FORA_DA_BASE]
    return [
        {**chunk, "corpus": "contrato", "orgao": contrato["orgao"]}
        for contrato in contratos
        for chunk in cortar(contrato["arquivo"], ler_pdf(Path("data/raw", contrato["arquivo"])))
    ]


def guardar(nome: str, chunks: list[dict]) -> int:
    vetores = []
    for inicio in range(0, len(chunks), LOTE):
        vetores += gerar_embeddings([c["texto"] for c in chunks[inicio : inicio + LOTE]])

    # Recria a coleção do zero, para não sobrar pedaço de uma versão antiga.
    banco = abrir_banco()
    if nome in [c.name for c in banco.list_collections()]:
        banco.delete_collection(nome)
    colecao = banco.create_collection(nome, configuration={"hnsw": {"space": "cosine"}})
    colecao.add(
        ids=[f"{c.get('contrato') or c['documento']}#{i}" for i, c in enumerate(chunks)],
        embeddings=vetores,
        documents=[c["texto"] for c in chunks],
        metadatas=[
            {k: v for k, v in c.items() if k != "texto" and v is not None} for c in chunks
        ],
    )
    return colecao.count()


def indexar(nome: str = COLECAO, cortar=por_clausula) -> int:
    return guardar(nome, carregar_chunks(cortar))


def indexar_leis() -> int:
    return guardar(COLECAO_LEIS, carregar_leis())


if __name__ == "__main__":
    inicio = time.perf_counter()
    contratos, leis = indexar(), indexar_leis()
    segundos = time.perf_counter() - inicio
    print(f"{contratos} pedaços de contratos e {leis} de leis guardados em {segundos:.0f} s")
