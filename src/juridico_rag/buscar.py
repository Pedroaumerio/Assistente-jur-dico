"""Busca vetorial: acha os pedaços com significado mais próximo da pergunta."""

import argparse

from juridico_rag.indexar import COLECAO, COLECAO_LEIS, abrir_banco, gerar_embeddings


def buscar(
    pergunta: str, quantos: int = 5, contrato: str | None = None, colecao: str = COLECAO
) -> list[dict]:
    """Devolve os pedaços mais próximos, do melhor para o pior."""
    resultado = abrir_banco().get_collection(colecao).query(
        query_embeddings=gerar_embeddings([pergunta]),
        n_results=quantos,
        where={"contrato": contrato} if contrato else None,
    )
    return [
        # O Chroma devolve distância (0 = igual). Viramos para nota (1 = igual).
        {**etiqueta, "texto": texto, "nota": 1 - distancia}
        for etiqueta, texto, distancia in zip(
            resultado["metadatas"][0], resultado["documents"][0], resultado["distances"][0]
        )
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pergunta")
    parser.add_argument("--contrato", help="nome do arquivo, para buscar só nele")
    parser.add_argument("--leis", action="store_true", help="busca nas leis, e não nos contratos")
    parser.add_argument("--quantos", type=int, default=5)
    args = parser.parse_args()

    colecao = COLECAO_LEIS if args.leis else COLECAO
    for r in buscar(args.pergunta, args.quantos, args.contrato, colecao):
        onde = f"art. {r['artigo']}" if args.leis else f"{r['orgao']}, pág. {r['pagina']}"
        print(f"{r['nota']:.2f}  {onde} | {r['titulo'][:70]}")
        print(f"      {' '.join(r['texto'].split())[:220]}\n")
