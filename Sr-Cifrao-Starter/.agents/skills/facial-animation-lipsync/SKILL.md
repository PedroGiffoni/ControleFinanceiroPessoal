---
name: facial-animation-lipsync
description: Integra TTS local pt-BR, morphs faciais e sincronização de fala.
---

# facial-animation-lipsync

## Quando usar
Integra TTS local pt-BR, morphs faciais e sincronização de fala.

## Procedimento
Use docs/05-voz-e-ia.md. Teste voz de navegador local e alternativa Piper, confira licenças. Gere WAV e marcas Rhubarb phonetic quando possível; mapear A–H/X ao bico, controlar pelo currentTime. Prototipe boca aproximada se não houver marcas; não rotule como lip sync preciso. Implemente cancelamento, mute e fallback textual.

## Entregáveis
Adaptador de fala, mapa de visemas, testes de cinco frases, inventário de licenças.

## Critérios de aceite
Fala inteligível, bico neutro no fim, sem áudio automático ou sobreposto.

## Regras transversais
Leia AGENTS.md e os contratos pertinentes. Preserve a identidade aprovada e a aplicação existente. Priorize ferramentas gratuitas locais; registre dependências, licenças, limitações e testes reais. Se uma capacidade estiver indisponível, forneça instruções reproduzíveis e declare o que falta. Não sobrescreva trabalho aprovado nem publique sem autorização.
