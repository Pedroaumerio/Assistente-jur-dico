import json

from juridico_rag import separar as modulo


def trechos(*textos):
    return [{"texto": t} for t in textos]


def test_juntar_alterna_e_nao_repete():
    juntos = modulo.juntar([trechos("a", "b", "c"), trechos("x", "a", "y")], 4)
    assert [t["texto"] for t in juntos] == ["a", "x", "b", "c"]


def simular(monkeypatch, partes):
    """O Qwen3 de mentira devolve as partes prontas; a busca devolve o nome do que foi buscado."""
    feitas = []
    monkeypatch.setattr(modulo, "perguntar_ao_modelo", lambda *_: json.dumps({"perguntas": partes}))
    monkeypatch.setattr(
        modulo, "buscar", lambda p, *_: feitas.append(p) or trechos(*(f"{p} {n}" for n in range(5)))
    )
    return modulo.buscar_por_assunto("original"), feitas


def test_pergunta_simples_usa_o_texto_da_pessoa(monkeypatch):
    achados, feitas = simular(monkeypatch, ["versão reescrita"])
    assert feitas == ["original"] and len(achados) == 5


def test_modelo_sem_resposta_usa_a_original(monkeypatch):
    assert simular(monkeypatch, [])[1] == ["original"]


def test_pergunta_dupla_faz_duas_buscas(monkeypatch):
    achados, feitas = simular(monkeypatch, ["água", "luz"])
    assert feitas == ["água", "luz"]
    assert [t["texto"] for t in achados] == ["água 0", "luz 0", "água 1", "luz 1", "água 2", "luz 2"]
