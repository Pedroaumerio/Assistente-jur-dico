"""Cada caso aqui veio de um contrato real da base."""

import pytest

from juridico_rag.chunking import TAMANHO_MAXIMO, achar_titulo, linhas_limpas, por_clausula


@pytest.mark.parametrize(
    ("linha", "numero_atual", "esperado"),
    [
        ("CLÁUSULA QUINTA – PREÇO", 4, 5),
        ("CLÁUSULA 3ª – DO PRAZO", 2, 3),
        ("CLÁUSULA VIGÉSIMA PRIMEIRA– ALTERAÇÃO", 20, 21),
        ("10. CLÁUSULA DÉCIMA - REAJUSTE", 9, 10),
        ("CLAÚSULA DÉCIMA SÉTIMA – DA PUBLICAÇÃO", 16, 17),  # acento trocado
        ("CLÁUSULA NOVA - OBRIGAÇÕES DA LOCADORA", 8, 9),  # "nona" digitado errado
        ("5 – DOS IMPOSTOS TAXAS E OUTRAS DESPESAS –", 4, 5),
        # Parecem título, mas não são:
        ("Cláusula Nona deste instrumento.", 4, None),
        ("cláusulas e condições:", 0, None),
        ("13.709/2018, em relação a quaisquer dados pessoais", 11, None),
        ("5.1. O preço do aluguel mensal será de R$ 100.000,00", 5, None),
        ("3 – DOS IMPOSTOS E TAXAS", 7, None),  # fora de sequência
    ],
)
def test_achar_titulo(linha, numero_atual, esperado):
    assert achar_titulo(linha, numero_atual) == esperado


def test_clausula_guarda_numero_e_paginas():
    paginas = [
        {"pagina": 1, "texto": "CONTRATO\nCLÁUSULA PRIMEIRA – DO OBJETO\nLocação."},
        {"pagina": 2, "texto": "Do imóvel.\nCLÁUSULA SEGUNDA – DO PRAZO\n12 meses."},
    ]
    abertura, objeto, prazo = por_clausula("a.pdf", paginas)
    assert abertura["clausula"] == 0
    assert (objeto["clausula"], objeto["pagina"], objeto["pagina_fim"]) == (1, 1, 2)
    assert (prazo["clausula"], prazo["pagina"]) == (2, 2)
    assert "12 meses" in prazo["texto"]


def test_clausula_longa_e_dividida_no_subitem():
    itens = "\n".join(f"1.{n}. " + "x" * 400 for n in range(1, 9))
    paginas = [{"pagina": 1, "texto": "CLÁUSULA PRIMEIRA – DO OBJETO\n" + itens}]
    chunks = por_clausula("a.pdf", paginas)
    assert len(chunks) > 1
    assert all(c["clausula"] == 1 for c in chunks)
    assert all(len(c["texto"]) <= TAMANHO_MAXIMO for c in chunks)
    assert all(c["texto"].startswith("1.") for c in chunks[1:])


def test_remove_rodape_repetido():
    paginas = [{"pagina": n, "texto": f"Texto {'abc'[n - 1]}\nPágina {n} de 3"} for n in (1, 2, 3)]
    assert [linha for _, linha in linhas_limpas(paginas)] == ["Texto a", "Texto b", "Texto c"]
