import re

import pytest

from juridico_rag.leis import NOMES, PASTA, limpar, linhas_da_lei, por_artigo

INQUILINATO = "lei_8245_1991.txt"
LICITACOES = "lei_14133_2021.txt"


def cortar(arquivo):
    texto = (PASTA / arquivo).read_text(encoding="utf-8")
    return texto, por_artigo(arquivo, texto)


@pytest.mark.parametrize(
    "arquivo, ultimo, vetados, com_letra",
    [(INQUILINATO, 90, {87, 88}, ["54-A"]), (LICITACOES, 194, {172, 188}, ["44-A", "184-A"])],
)
def test_todos_os_artigos_menos_os_vetados(arquivo, ultimo, vetados, com_letra):
    artigos = list(dict.fromkeys(c["artigo"] for c in cortar(arquivo)[1]))
    assert [a for a in artigos if "-" in a] == com_letra
    assert [int(a) for a in artigos if "-" not in a] == [
        n for n in range(1, ultimo + 1) if n not in vetados
    ]


@pytest.mark.parametrize("arquivo", NOMES)
def test_nenhuma_linha_se_perde(arquivo):
    texto, chunks = cortar(arquivo)
    linhas = linhas_da_lei(texto)
    inicio = next(i for i, linha in enumerate(linhas) if linha.startswith("Art. 1º"))
    cortadas = {linha for c in chunks for linha in c["texto"].splitlines()}
    titulo = re.compile(r"(TÍTULO|CAPÍTULO|SEÇÃO|SUBSEÇÃO) [IVXL]+$", re.IGNORECASE)
    perdidas = [
        linha
        for anterior, linha in zip(linhas[inicio - 1 :], linhas[inicio:])
        if linha not in cortadas and not titulo.match(linha) and not titulo.match(anterior)
    ]
    assert perdidas == []


def test_pedaco_diz_a_lei_o_assunto_e_o_artigo():
    artigo = next(c for c in cortar(INQUILINATO)[1] if c["artigo"] == "35")
    assert artigo["corpus"] == "lei"
    assert artigo["titulo"] == "Lei 8.245/1991 (Lei do Inquilinato) - Das benfeitorias"
    assert artigo["texto"].startswith("Das benfeitorias\nArt. 35.")


def test_artigo_grande_repete_o_comeco_em_cada_pedaco():
    partes = [c["texto"] for c in cortar(LICITACOES)[1] if c["artigo"] == "75"]
    assert len(partes) > 1
    assert all("Art. 75. É dispensável a licitação:" in p for p in partes)


def test_limpar_tira_aviso_do_site_e_guarda_o_decreto():
    assert limpar("§ 1o Vale a regra. (Incluído pela Lei nº 12.112, de 2009)") == "§ 1º Vale a regra."
    assert limpar("até R$ 8,00. (Vide Decreto nº 1, de 2024) Vigência (Vide Decreto nº 2, de 2025) Vigência") == (
        "até R$ 8,00. (Vide Decreto nº 1, de 2024) (Vide Decreto nº 2, de 2025)"
    )
    assert limpar("A locação regula - se por esta lei") == "A locação regula-se por esta lei"
