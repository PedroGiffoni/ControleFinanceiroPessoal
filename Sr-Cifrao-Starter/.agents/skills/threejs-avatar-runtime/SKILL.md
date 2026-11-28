---
name: threejs-avatar-runtime
description: Implementa renderizador web transparente e adaptável para mascote em aplicação local.
---

# threejs-avatar-runtime

## Quando usar
Implementa renderizador web transparente e adaptável para mascote em aplicação local.

## Procedimento
Inspecione stack e preserve framework. Use GLTFLoader e AnimationMixer; canvas alpha, resize, luzes, crossfade. Carregue lite por padrão, lazy-load, pause fora da tela, descarte recursos. Separe DOM acessível, controles e fallback. Teste os dois temas, mobile layout e reduced motion.

## Entregáveis
Componente, demo local, documentação de integração e benchmarks.

## Critérios de aceite
Chat não bloqueado por 3D; ausência de fundo opaco; fallback sem WebGL e cleanup.

## Regras transversais
Leia AGENTS.md e os contratos pertinentes. Preserve a identidade aprovada e a aplicação existente. Priorize ferramentas gratuitas locais; registre dependências, licenças, limitações e testes reais. Se uma capacidade estiver indisponível, forneça instruções reproduzíveis e declare o que falta. Não sobrescreva trabalho aprovado nem publique sem autorização.
