"""Confere se a prova (gold.jsonl) está bem montada e fiel aos contratos."""

import json
import re
from pathlib import Path

import pytest

from juridico_rag.chunking import por_clausula
from juridico_rag.ingestao import ler_pdf

GOLD = [json.loads(l) for l in Path("data/gold.jsonl").read_text(encoding="utf-8").splitlines()]


def normal(texto: str) -> str:
    return re.sub(r"\s+", " ", texto)


def test_ids_sem_repetir():
    ids = [item["id"] for item in GOLD]
    assert len(ids) == len(set(ids))


def test_conjunto_e_tipo_combinam_com_as_fontes():
    for item in GOLD:
        assert item["conjunto"] in {"desenvolvimento", "teste_final"}, item["id"]
        clausulas = {fonte["clausula"] for fonte in item["fontes"]}
        esperado = ("sem_resposta", "simples", "varias_clausulas")[min(len(clausulas), 2)]
        assert item["tipo"] == esperado, item["id"]


@pytest.mark.parametrize("item", GOLD, ids=lambda item: str(item["id"]))
def test_gabarito_existe_no_contrato(item):
    # Sem resposta no contrato = sem fonte. Com resposta = pelo menos uma fonte.
    assert (item["resposta"] is None) == (item["fontes"] == [])

    caminho = Path("data/raw", item["contrato"])
    if not caminho.exists():
        pytest.skip("contrato não baixado: rode juridico_rag.baixar")
    paginas = ler_pdf(caminho)
    chunks = por_clausula(item["contrato"], paginas)
    for fonte in item["fontes"]:
        trecho = normal(fonte["trecho"])
        assert trecho in normal(paginas[fonte["pagina"] - 1]["texto"])
        assert any(c["clausula"] == fonte["clausula"] and trecho in normal(c["texto"]) for c in chunks)
