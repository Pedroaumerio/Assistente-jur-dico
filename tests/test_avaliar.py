from juridico_rag.avaliar import posicao_completa

TRECHOS = [{"texto": "multa de\n10%"}, {"texto": "outra coisa"}, {"texto": "prazo de 60 dias"}]


def item(*frases):
    return {"fontes": [{"trecho": f} for f in frases]}


def test_acha_mesmo_com_quebra_de_linha():
    assert posicao_completa(item("multa de 10%"), TRECHOS) == 1


def test_duas_fontes_vale_a_mais_distante():
    assert posicao_completa(item("multa de 10%", "60 dias"), TRECHOS) == 3


def test_faltou_uma_fonte_nao_conta():
    assert posicao_completa(item("multa de 10%", "caução"), TRECHOS) is None
