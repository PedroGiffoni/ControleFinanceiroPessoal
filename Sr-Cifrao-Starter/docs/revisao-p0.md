# Entrega P0 · Sr. Cifrão

Esta rodada reuniu o diagnóstico do ambiente, o plano de implementação e os três estudos de arte para a escolha de direção em P1. O kit está em `Sr-Cifrao-Starter/`, ao lado do aplicativo desktop. A proposta de integração passa por uma demo isolada em localhost com eventos fictícios. [Relatório de ambiente](environment-report.md) · [Plano e matriz de aceite](plano-de-implementacao.md).

## Propostas visuais

| Proposta | Características observadas |
|---|---|
| [A · Clássico](../assets/concepts/sr-cifrao-a-classico.png) | Silhueta ereta, cartola alta e casaco longo de ouro envelhecido. A aba e as lapelas são as curvas que mais definem o contorno. |
| [B · Carismático](../assets/concepts/sr-cifrao-b-carismatico.png) | Corpo arredondado, olhos maiores, casaco curto e palma aberta. O gesto ocupa mais espaço lateral na composição. |
| [C · Premium](../assets/concepts/sr-cifrao-c-premium.png) | Proporções esguias, casaco estruturado, lapelas com contorno grafite e cifrão polido. |

Os três estudos apresentam um pato idoso de corpo inteiro em três quartos, penas marfim, tufos grisalhos, bico âmbar, óculos, bengala e um cifrão destacado à esquerda de quem vê. A prancha aplica os fundos `#F7F8FA` e `#15181E` aos mesmos PNGs. Os contornos, os pés, a cartola, a bengala e o cifrão são visíveis nos dois temas. Os dourados ainda serão ajustados no material do Blender, em especial os reflexos do tecido nas propostas A e B. [Comparação lado a lado](../assets/concepts/index.html) · [Prancha com os dois fundos](../assets/previews/prova-temas-p0.png).

As imagens foram geradas no ImageGen integrado a partir do briefing. A proposta A recebeu uma nova geração para recuperar margem em cima e embaixo. B e C receberam uma segunda passagem para limpar a composição. As referências nessas duas passagens foram as próprias provas iniciais. As imagens são estudos raster para orientar o turnaround, a expressão e a modelagem. [Prompts executados](../prompts/concepts-p0-executados.md) · [Registro de procedência](../assets/LICENSES.md).

## Evidências desta rodada

| Verificação | Resultado |
|---|---|
| Integridade do ZIP | SHA-256 de cada entrada comparado com o arquivo extraído via `Get-FileHash`. Os 38 arquivos coincidem. |
| Contrato de eventos | `Test-Json -SchemaFile` aceitou os oito exemplos fictícios e rejeitou `ui.preview_action` com `clip_desconhecido`. Os 21 clips do manifesto são únicos e coincidem com os clips permitidos pelo schema. |
| Dimensões e transparência | Os três PNGs têm 1024 × 1536 px e quatro canais. `System.Drawing.Bitmap` registrou alfa máximo de 1/255 em todo o perímetro de A e B, e de 0/255 em C. A composição visual da prancha confirmou fundo aparente em volta do personagem e no vão junto ao cifrão. |
| Galeria | O Chrome em localhost exibiu as seis vistas, os três links individuais e os rótulos dos dois temas. |
| Ferramentas locais | Blender 5.3.0 executou em background e o operador glTF estava disponível. Microsoft Daniel gerou um WAV em memória a partir de uma frase fictícia em pt-BR. WebGL 1 e 2 renderizaram um pixel de teste na RTX 4070 SUPER pelo Chrome. O Qt WebEngine permanece pendente. |

## Próxima decisão

Registrar a escolha entre A, B e C, com os ajustes desejados. A direção escolhida define o turnaround de quatro vistas, as oito expressões e as poses com acessórios. Malha, rig, morphs, arquivos GLB, clipes de animação, benchmarks e integração são entregas previstas nas etapas seguintes. [Roteiro de arte e produção](02-arte-e-producao.md) · [Roadmap e QA](06-roadmap-qa.md).

Pedro escolheu **C — Premium** após esta rodada. [Modelo e provas de P1](revisao-p1.md).
