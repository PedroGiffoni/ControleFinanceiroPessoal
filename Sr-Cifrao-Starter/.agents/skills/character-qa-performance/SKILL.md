---
name: character-qa-performance
description: Valida arte, animações, voz, acessibilidade, exportação e desempenho mensurável.
---

# character-qa-performance

## Quando usar
Valida arte, animações, voz, acessibilidade, exportação e desempenho mensurável.

## Procedimento
Execute matriz docs/06-roadmap-qa.md por fase. Inspecione GLB e render em claro/escuro, compare lite/full, teste falta de asset, falha da IA, voz, interrupção e reduced motion. Meça FPS, draw calls, tamanho e 20 ciclos de montagem; anote hardware e método. Faça regressão antes de integrar.

## Entregáveis
Relatório com resultados reais, evidências, falhas e ações corretivas.

## Critérios de aceite
Não marque pendência como aprovada; documente desvios e fallback.

## Regras transversais
Leia AGENTS.md e os contratos pertinentes. Preserve a identidade aprovada e a aplicação existente. Priorize ferramentas gratuitas locais; registre dependências, licenças, limitações e testes reais. Se uma capacidade estiver indisponível, forneça instruções reproduzíveis e declare o que falta. Não sobrescreva trabalho aprovado nem publique sem autorização.
