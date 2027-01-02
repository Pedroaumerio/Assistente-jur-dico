import pytest

from juridico_rag.planejar import onde_procurar


@pytest.mark.parametrize("pergunta, onde", [
    ("Qual o valor do aluguel?", "contrato"),
    ("O representante legal pode assinar?", "contrato"),
    ("O que a lei diz sobre sublocação?", "lei"),
    ("Pela lei, ele pode sair antes do fim do contrato?", "lei"),
    ("A lei obriga o dono a dar recibo?", "lei"),
    ("A multa deste contrato está de acordo com a lei?", "os_dois"),
    ("Essa cláusula é compatível com a Lei do Inquilinato?", "os_dois"),
    ("O contrato e a lei dizem a mesma coisa?", "os_dois"),
])  # fmt: skip
def test_onde_procurar(pergunta, onde):
    assert onde_procurar(pergunta) == onde
