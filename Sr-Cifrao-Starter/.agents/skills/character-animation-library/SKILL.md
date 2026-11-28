---
name: character-animation-library
description: Produz clips corporais de repouso, fala, reação, gestos e locomoção.
---

# character-animation-library

## Quando usar
Produz clips corporais de repouso, fala, reação, gestos e locomoção.

## Procedimento
Use manifest como contrato; implemente P2 antes de P3. Crie loops em lugar fixo e one-shots com retorno neutro; mantenha entradas/saídas consistentes. Não grave fala facial em tracks corporais concorrentes. Teste crossfade, cancelamento e blend.

## Entregáveis
Ações BLEND nomeadas, previews e duração real registrada.

## Critérios de aceite
Loops sem salto, transições naturais, clips corretos em ambos GLB.

## Regras transversais
Leia AGENTS.md e os contratos pertinentes. Preserve a identidade aprovada e a aplicação existente. Priorize ferramentas gratuitas locais; registre dependências, licenças, limitações e testes reais. Se uma capacidade estiver indisponível, forneça instruções reproduzíveis e declare o que falta. Não sobrescreva trabalho aprovado nem publique sem autorização.
