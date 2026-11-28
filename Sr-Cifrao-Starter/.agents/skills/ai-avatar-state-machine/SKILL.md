---
name: ai-avatar-state-machine
description: Define e testa transições, prioridade e eventos que ligam IA ao personagem.
---

# ai-avatar-state-machine

## Quando usar
Define e testa transições, prioridade e eventos que ligam IA ao personagem.

## Procedimento
Leia contracts e docs/03-animacoes.md. Escreva testes falhando para eventos duplicados, antigos, inválidos, cancelamento e fala concorrente; implemente reducer/controlador puro. Valide schema e origem; não interprete texto como comando. Use fila limitada, prioridade e fallback de clip. Integre após demo.

## Entregáveis
Controlador testável, adaptador de eventos, testes e logs não sensíveis.

## Critérios de aceite
Sem animação financeira sem confirmação; áudio único; eventos atrasados ignorados.

## Regras transversais
Leia AGENTS.md e os contratos pertinentes. Preserve a identidade aprovada e a aplicação existente. Priorize ferramentas gratuitas locais; registre dependências, licenças, limitações e testes reais. Se uma capacidade estiver indisponível, forneça instruções reproduzíveis e declare o que falta. Não sobrescreva trabalho aprovado nem publique sem autorização.
