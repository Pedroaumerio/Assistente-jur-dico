import json

from juridico_rag import citar_lei as modulo

TRECHOS = [
    {"titulo": "Lei X - Do aluguel", "artigo": "1", "texto": "Do aluguel\nArt. 1º Regra.\n§ 1º Exceção."},
    {"titulo": "Lei X - Da multa", "artigo": "2", "texto": "Da multa\nArt. 2º Casos:\n[...]\nI - atraso;\nII - dano."},
]


def test_paragrafo_vem_com_o_comeco_do_artigo():
    texto, fontes = modulo.citar(TRECHOS, [(2, 3)])
    assert texto == "Lei X [L2]:\nArt. 2º Casos:\nII - dano."
    assert fontes == [("L2", TRECHOS[1])]


def test_nada_escolhido_nao_cita_nada():
    assert modulo.citar(TRECHOS, []) == ("", [])


def test_modelo_so_pode_escolher_codigos_que_existem(monkeypatch):
    formatos = []

    def modelo(instrucoes, mensagem, formato):
        formatos.append(formato)
        return json.dumps({"linhas": ["L2.2", "L1.1", "L2.2"]})

    monkeypatch.setattr(modulo, "perguntar_ao_modelo", modelo)
    assert modulo.escolher_linhas("pergunta", TRECHOS) == [(2, 2), (1, 1)]
    linhas = formatos[0]["properties"]["linhas"]
    assert linhas["items"]["enum"] == ["L1.1", "L1.2", "L2.1", "L2.2", "L2.3"]
    assert linhas["maxItems"] == modulo.MAX_LINHAS
