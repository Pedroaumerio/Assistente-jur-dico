# Decisões do projeto

## Contratos reais, e não sintéticos
A base usa contratos públicos de locação, baixados do PNCP. Eles trazem problemas que um contrato
inventado não teria: PDF escaneado, erro de digitação, numeração irregular. Contratos fictícios
entram só em testes que os reais não cobrem, como injeção de prompt, e sempre marcados como fictícios.

**Custo da escolha:** o gabarito precisa ser escrito e conferido à mão.

## Lei do Inquilinato e Lei de Licitações, e não o CDC
Nos contratos da base, um órgão público aluga um imóvel, o que em geral não é relação de consumo. Por
isso a base de leis começa pela Lei 8.245/91 (locação) e pela Lei 14.133/2021 (contratos públicos). O
CDC só entra se o projeto incluir contratos de consumo.

## Perguntas de desenvolvimento separadas do teste final
Cada pergunta do `data/gold.jsonl` tem dois campos:

- `conjunto`: `desenvolvimento` (pode ser usada para ajustar o sistema) ou `teste_final` (medida uma
  vez só, no fim).
- `tipo`: `simples` (uma cláusula), `varias_clausulas` (precisa juntar cláusulas) ou `sem_resposta`
  (o sistema deve recusar). Os tipos `comparacao` e `contrato_e_lei` entram com as próximas perguntas.

As 34 primeiras perguntas são de desenvolvimento, porque o sistema já foi ajustado olhando para elas.

## Texto das leis guardado no repositório
Os arquivos de `data/leis/` foram salvos do site do Planalto em 01/01/2027. O site não respondeu aos
programas, então o texto foi salvo pelo navegador. Ele é público e não tem dados pessoais.

- **Lei 8.245/91:** versão compilada do próprio Planalto.
- **Lei 14.133/2021:** versão normal, sem os trechos que a página mostra riscados.

O corte (`leis.py`) tira os trechos vetados e mantém os avisos "(Vide Decreto...)", porque alguns
valores em reais da Lei 14.133 são atualizados por decreto e o número escrito no artigo fica antigo.
Se uma lei mudar, o arquivo precisa ser salvo de novo.

## A lei é copiada, e não explicada pelo modelo
Ao explicar artigos com outras palavras, o Qwen3 perdia condições, como "desde que autorizadas" no art. 35
da Lei 8.245/91. Agora ele só escolhe as linhas, e o código copia o texto exato. Contrato e lei são
respondidos em separado e juntados no fim, com citações diferentes: `[1]` é contrato e `[L1]` é lei.

## A lei só entra quando a pergunta fala em lei
- **Decidido por regra no código:** o Qwen3 acertou o lugar certo em 4 de 8 perguntas de teste.
- **Sem consulta automática à lei quando o contrato não responde:** nesse modo, ele inventou que a lei
  permitiria festa no imóvel.
- **Busca com duas versões da pergunta**, a original e uma em termos jurídicos. Em 12 perguntas de teste,
  o artigo certo veio entre os trechos lidos em 11 só com a original (5 trechos) e em 12 com as duas
  (6 trechos).
