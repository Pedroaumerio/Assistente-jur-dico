import json

from juridico_rag import responder as modulo
from juridico_rag.responder import fontes_citadas

TRECHOS = [{"orgao": "A"}, {"orgao": "B"}, {"orgao": "C"}]


def test_fontes_citadas_sem_repetir_e_em_ordem():
    fontes = fontes_citadas("Aviso de 30 dias [3]. Sem multa [1, 3].", TRECHOS)
    assert [n for n, _ in fontes] == ["1", "3"]
    assert fontes[0][1]["orgao"] == "A"


def test_ignora_fonte_inventada():
    assert fontes_citadas("O prazo é de 60 dias [9].", TRECHOS) == []


def test_sem_citacao():
    assert fontes_citadas("Não encontrei essa informação nos contratos.", TRECHOS) == []


def simular(monkeypatch, rascunho, ficha):
    """Troca a busca e o Qwen3 por respostas prontas, para testar só as decisões."""
    monkeypatch.setattr(modulo, "buscar_por_assunto", lambda *_: [{"orgao": "X", "titulo": "T", "pagina": 1, "texto": "a"}])
    monkeypatch.setattr(
        modulo,
        "perguntar_ao_modelo",
        lambda instrucoes, mensagem, formato=None: json.dumps(ficha) if formato else rascunho,
    )
    return modulo.responder("pergunta")


def test_resposta_conferida_passa(monkeypatch):
    r = simular(monkeypatch, "Pode. [1]", {"mesmo_assunto": True, "sustentada": True})
    assert r["resposta"] == "Pode. [1]" and len(r["fontes"]) == 1


def test_resposta_deduzida_e_barrada(monkeypatch):
    r = simular(monkeypatch, "Pode. [1]", {"mesmo_assunto": False, "sustentada": True})
    assert r["resposta"] == modulo.NAO_ENCONTREI and r["fontes"] == []


def test_resposta_sem_fonte_e_barrada(monkeypatch):
    r = simular(monkeypatch, "Pode.", {"mesmo_assunto": True, "sustentada": True})
    assert r["resposta"] == modulo.NAO_ENCONTREI


def simular_numeros(monkeypatch, respostas):
    """O Qwen3 de mentira devolve uma resposta de cada vez; a conferência sempre aprova."""
    fila = iter(respostas)
    trecho = {"orgao": "X", "titulo": "T", "pagina": 1, "texto": "limite de 60 meses"}
    ficha = json.dumps({"mesmo_assunto": True, "sustentada": True})
    monkeypatch.setattr(modulo, "buscar_por_assunto", lambda *_: [trecho])
    monkeypatch.setattr(
        modulo, "perguntar_ao_modelo", lambda i, m, formato=None: ficha if formato else next(fila)
    )
    return modulo.responder("pergunta")


def test_numero_inventado_e_corrigido(monkeypatch):
    r = simular_numeros(monkeypatch, ["Até 78 meses [1].", "Até 60 meses [1]."])
    assert r["resposta"] == "Até 60 meses [1]." and r["rascunho"] == "Até 78 meses [1]."


def test_numero_inventado_duas_vezes_e_barrado(monkeypatch):
    r = simular_numeros(monkeypatch, ["Até 78 meses [1].", "Até 72 meses [1]."])
    assert r["resposta"] == modulo.NAO_ENCONTREI and r["fontes"] == []


def test_tira_so_a_frase_com_fonte_inventada():
    resposta = "Não recebe de volta [3]. Além disso, paga a manutenção [12.8]."
    assert modulo.tirar_sem_fonte(resposta, TRECHOS) == "Não recebe de volta [3]."
    assert modulo.tirar_sem_fonte("Vale até 1.500 reais [1]. Sem multa.", TRECHOS) == (
        "Vale até 1.500 reais [1]. Sem multa."
    )


def test_contrato_e_lei_ficam_separados(monkeypatch):
    contrato = {"resposta": "Renuncia [1].", "fontes": [("1", {})], "trechos": [{}], "rascunho": "r"}
    lei = {"resposta": "Lei X [L1]:\nArt. 1º", "fontes": [("L1", {})], "trechos": [{}], "rascunho": "r"}
    monkeypatch.setattr(modulo, "planejar", lambda p: {"tema": "multa", "pergunta_juridica": p})
    monkeypatch.setattr(modulo, "buscar", lambda *_: [])
    monkeypatch.setattr(modulo, "buscar_na_lei", lambda *_: [])
    monkeypatch.setattr(modulo, "responder_com_contrato", lambda *_: contrato)
    monkeypatch.setattr(modulo, "responder_com_lei", lambda *_: lei)
    r = modulo.responder("A multa do contrato respeita a lei?")
    assert r["resposta"].startswith("No contrato: Renuncia [1].\n\nNa lei: Lei X [L1]:")
    assert r["resposta"].endswith(modulo.AVISO)
    assert [n for n, _ in r["fontes"]] == ["1", "L1"]
