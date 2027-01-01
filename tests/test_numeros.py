from juridico_rag.numeros import numeros_sem_origem

PRAZO = "A vigência será de 14 (quatorze) meses, até o limite de 60 (sessenta) meses."


def test_pega_numero_inventado():
    assert numeros_sem_origem("Até 78 (setenta e oito) meses, no limite de 60 [1].", "", [PRAZO]) == ["78"]


def test_escrita_diferente_e_o_mesmo_numero():
    trecho = "Multa de 03 aluguéis, no total de R$ 1.500,00, em dez dias e sessenta e duas horas."
    assert numeros_sem_origem("Multa de 3 aluguéis, R$ 1.500, em 10 dias e 62 horas.", "", [trecho]) == []


def test_extenso_composto_nao_libera_as_partes():
    assert numeros_sem_origem("São 60 dias.", "", ["prazo de sessenta e dois dias"]) == ["60"]


def test_citacao_nao_conta_mas_numero_da_pergunta_vale():
    assert numeros_sem_origem("Não, 45 dias não bastam [1, 2].", "Posso avisar 45 dias antes?", [PRAZO]) == []


def test_meses_viram_anos():
    assert numeros_sem_origem("São 5 anos.", "", [PRAZO]) == []
    assert numeros_sem_origem("São 6 anos.", "", [PRAZO]) == ["6"]


def test_conta_certa_passa_e_errada_nao():
    trechos = [PRAZO, "Aluguel mensal de R$ 21.344,00."]
    conta = "60 meses x R$ 21.344,00 = R$ {}"
    assert numeros_sem_origem(conta.format("1.280.640,00"), "", trechos) == []
    assert numeros_sem_origem(conta.format("1.380.640,00"), "", trechos) == ["1.380.640,00"]
