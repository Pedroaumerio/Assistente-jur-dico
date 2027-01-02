"""Conversa com o modelo que escreve (Qwen3), rodando no Ollama."""

import ollama

MODELO = "qwen3:8b"


def perguntar_ao_modelo(instrucoes: str, mensagem: str, formato: dict | None = None) -> str:
    return ollama.chat(
        model=MODELO,
        messages=[
            {"role": "system", "content": instrucoes},
            {"role": "user", "content": mensagem},
        ],
        think=False,
        format=formato,
        # temperature 0: menos criatividade. num_ctx: espaço para caberem os trechos.
        options={"temperature": 0, "num_ctx": 8192},
    ).message.content.strip()
