from juridico_rag.responder import fontes_citadas

TRECHOS = [{"orgao": "A"}, {"orgao": "B"}, {"orgao": "C"}]


def test_fontes_citadas_sem_repetir_e_em_ordem():
    fontes = fontes_citadas("Aviso de 30 dias [3]. Sem multa [1, 3].", TRECHOS)
    assert [n for n, _ in fontes] == [1, 3]
    assert fontes[0][1]["orgao"] == "A"


def test_ignora_fonte_inventada():
    assert fontes_citadas("O prazo é de 60 dias [9].", TRECHOS) == []


def test_sem_citacao():
    assert fontes_citadas("Não encontrei essa informação nos contratos.", TRECHOS) == []
