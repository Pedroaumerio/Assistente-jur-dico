"""Baixa do PNCP os contratos listados em data/contratos.csv."""

import csv
import time
from pathlib import Path
from urllib.request import urlopen

LISTA = Path("data/contratos.csv")
DESTINO = Path("data/raw")


def url_do_anexo(id_pncp: str, anexo: str) -> str:
    """Monta o endereço oficial do PDF. O id tem o formato cnpj/ano/sequencial."""
    cnpj, ano, sequencial = id_pncp.split("/")
    return (
        f"https://pncp.gov.br/pncp-api/v1/orgaos/{cnpj}"
        f"/contratos/{ano}/{sequencial}/arquivos/{anexo}"
    )


def baixar_todos() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    with open(LISTA, encoding="utf-8", newline="") as arquivo:
        contratos = list(csv.DictReader(arquivo))

    for contrato in contratos:
        caminho = DESTINO / contrato["arquivo"]
        if caminho.exists():
            print("já existe ", caminho.name)
            continue
        try:
            url = url_do_anexo(contrato["id_pncp"], contrato["anexo"])
            with urlopen(url, timeout=60) as resposta:
                conteudo = resposta.read()
        except OSError as erro:
            print("FALHOU    ", caminho.name, erro)
            continue
        # Só salva se for PDF mesmo (já caímos nessa uma vez).
        if b"%PDF" not in conteudo[:1024]:
            print("NÃO É PDF ", caminho.name)
            continue
        caminho.write_bytes(conteudo)
        print("baixado   ", caminho.name, len(conteudo) // 1024, "KB")
        time.sleep(1)  # pausa para não sobrecarregar o portal


if __name__ == "__main__":
    baixar_todos()
