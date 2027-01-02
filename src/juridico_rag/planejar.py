"""Decide se a pergunta precisa do contrato, da lei ou dos dois, e a traduz para a linguagem da lei."""

import json
import re

from juridico_rag.buscar import buscar
from juridico_rag.indexar import COLECAO_LEIS
from juridico_rag.modelo import perguntar_ao_modelo
from juridico_rag.separar import juntar

FALA_DA_LEI = re.compile(
    r"\b(leis?|(?<!representante )legal|legais|legalmente|ilegal|ilegais|legislação|inquilinato)\b", re.I
)
SO_A_LEI = re.compile(r"\b(pela|segundo a|conforme a|o que a) (lei|legislação)\b", re.I)
FALA_DO_CONTRATO = re.compile(r"\b(contratos?|cláusulas?)\b", re.I)
COMPARA = re.compile(r"\b(de acordo com|respeit\w+|compatíve\w+|compar\w+|contrari\w+|permitid\w+)\b", re.I)

PLANEJAMENTO = """Você prepara perguntas sobre contratos de locação. Nestes contratos, o órgão público
(município, prefeitura, secretaria, ministério, consórcio, escola) é sempre o LOCATÁRIO, e o dono do
imóvel é o LOCADOR.
Não responda a pergunta. Preencha, nesta ordem:
- tema: do que a pergunta trata, em poucas palavras, sem dizer "lei" nem "contrato".
- pergunta_juridica: a mesma pergunta com os termos que uma lei usaria no lugar das palavras do dia a
  dia (dono = locador; inquilino ou órgão público = locatário; obra ou reforma = benfeitoria;
  dinheiro de volta = indenização). Não acrescente assuntos."""

PLANO = {
    "type": "object",
    "properties": {
        "tema": {"type": "string"},
        "pergunta_juridica": {"type": "string"},
    },
    "required": ["tema", "pergunta_juridica"],
}


def onde_procurar(pergunta: str) -> str:
    """Regra simples: sem falar em lei, é o contrato. O Qwen3 errou metade destes casos no teste."""
    if not FALA_DA_LEI.search(pergunta):
        return "contrato"
    if SO_A_LEI.search(pergunta):  # "Pela lei, ele pode sair antes do fim do contrato?"
        return "lei"
    return "os_dois" if FALA_DO_CONTRATO.search(pergunta) or COMPARA.search(pergunta) else "lei"


def planejar(pergunta: str) -> dict:
    return json.loads(perguntar_ao_modelo(PLANEJAMENTO, pergunta, PLANO))


def buscar_na_lei(pergunta: str, pergunta_juridica: str, quantos: int = 6) -> list[dict]:
    """Busca com as duas versões: a jurídica acerta o vocabulário, a original guarda o sentido."""
    versoes = [pergunta_juridica.strip() or pergunta, pergunta]
    return juntar([buscar(p, quantos, colecao=COLECAO_LEIS) for p in versoes], quantos)
