import json

from juridico_rag import responder as modulo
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


def simular(monkeypatch, rascunho, ficha):
    """Troca a busca e o Qwen3 por respostas prontas, para testar só as decisões."""
    monkeypatch.setattr(modulo, "buscar", lambda *_: [{"orgao": "X", "titulo": "T", "pagina": 1, "texto": "a"}])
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
