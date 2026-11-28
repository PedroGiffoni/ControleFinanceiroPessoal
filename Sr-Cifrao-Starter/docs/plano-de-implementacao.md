# Plano de implementação do Sr. Cifrão

Pedro escolheu C — Premium. O mestre Blender refinado, as quatro vistas, as expressões e as poses estão disponíveis para a revisão visual de P1. A próxima fase do plano prepara a animação e a demo isolada. [Revisão P0](revisao-p0.md) · [Refinamento Premium](revisao-premium-r2.md).

O Controle Financeiro é um aplicativo desktop Python/PySide6. Seu assistente usa `RetratoParu`, com estados acionados na janela Qt, e há arquivos Three.js e GLBs no projeto. A primeira execução do Sr. Cifrão será uma demo web isolada em `demo/`, servida em localhost, com eventos fictícios. A integração com o desktop é tarefa de P4 e o ponto de inserção será decidido após a demo. [Relatório de ambiente](environment-report.md) · [Janela Qt](../../controle_financeiro/janela.py) · [RetratoParu](../../controle_financeiro/paru.py).

## Tarefas por fase

| Fase | Tarefas em ordem | Saída da fase |
|---|---|---|
| P0 · Ambiente | **P0-01** inventariar Python, Node, Blender em background, hardware, WebGL e voz local. **P0-02** localizar início, resposta, falha e confirmação no código do app. **P0-03** registrar procedência e riscos de identidade/licenças. **P0-04** propor estratégia de voz a partir do ambiente, com texto como caminho permanente. | Relatório de ambiente, plano, matriz de aceite e três propostas preparadas para avaliação. |
| P1 · Arte e modelo | **P1-01** comparar as três propostas de corpo inteiro sobre fundo claro e escuro. **P1-02** registrar a escolha e os ajustes de Pedro. **P1-03** desenhar frente, perfil, costas e 3/4 na mesma escala, oito expressões e poses com acessórios. **P1-04** modelar corpo, roupas, bico, olhos, pálpebras e props. **P1-05** acertar materiais PBR em ambos os fundos. **P1-06** criar rig e encaixes de mão. **P1-07** criar morph targets, testar poses extremas e renderizar PNG de repouso com transparência. | Referência aprovada, arquivo Blender mestre editável, mapa de rig e morphs, provas de pose e PNG para fallback. Revisão com Pedro antes da etapa animada. |
| P2 · MVP animado | **P2-01** testar o controlador de eventos e o cancelamento. **P2-02** criar os 12 clips P2 do manifest, incluindo as ações de carteira, moeda e cifrão. **P2-03** exportar GLBs lite e full com a mesma interface de clips, nós e morphs. **P2-04** montar a demo Three.js com assets locais e canvas transparente. **P2-05** provar voz local e movimento aproximado do bico onde houver suporte. **P2-06** validar pausa, movimento reduzido, áudio opt-in e fallback PNG/textual. | Demo em localhost com roteiro reproduzível, GLBs inspecionados e resultados dos testes de estados, voz e acessibilidade. Revisão com Pedro antes de expandir. |
| P3 · Expansão | **P3-01** produzir os nove clips P3 do manifest. **P3-02** ajustar contato e tempos das interações com props e testar interrupção no meio das ações. **P3-03** avaliar TTS local com marcas temporais e mapear visemas A–H/X. **P3-04** medir e otimizar lite/full no PC alvo. | Biblioteca completa, efeitos com reset previsível, avaliação de cinco frases em pt-BR e medições comparáveis. |
| P4 · Integração e QA | **P4-01** ligar os estados da conversa a um adaptador do app desktop. **P4-02** emitir efeitos financeiros a partir da confirmação de negócio no Python. **P4-03** executar regressão com dados sintéticos e testar ambos os temas, falhas, desempenho e recuperação. **P4-04** documentar execução, versão das ferramentas, inventário de licenças e resultados. | Integração revisada com a interface e o fluxo financeiro existentes operantes, fallback disponível e documentação reproduzível. |

O [manifest de animação](../contracts/animation-manifest.json) define os nomes dos clips, nós e morphs. As durações são alvos de produção. Para a voz, testar primeiro uma opção pt-BR local do ambiente, dentro do runtime onde será usada. P2 pode entregar a demo com fallback textual se a voz do navegador estiver indisponível. Em P3, avaliar Piper somente após revisar a licença do motor e o `MODEL_CARD` da voz selecionada. Rhubarb em modo fonético é um candidato para marcas aproximadas. A inteligibilidade e o movimento do bico serão avaliados com as cinco frases do briefing. [Voz e IA do kit](05-voz-e-ia.md) · [Licenciamento do Piper](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md) · [Vozes do Piper](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/VOICES.md) · [Reconhecedor fonético do Rhubarb](https://github.com/DanielSWolf/rhubarb-lip-sync#phonetic).

## Testes primeiro para eventos e recuperação

Em P2, confirmar as interfaces de teste abaixo antes de escrever os casos. Para cada comportamento, escrever um teste que falhe pelo motivo esperado e implementar a menor mudança que o faça passar. Usar um adaptador de voz controlável em teste para disparar início, fim e erro. Exercitar o controlador pela entrada pública de eventos e pelos resultados observáveis no texto, comandos de áudio e intenção de animação. A avaliação de WebGL, sincronia e qualidade visual usa a demo em execução.

| Interface para teste | Primeiros comportamentos a provar | Evidência |
|---|---|---|
| Entrada do controlador com eventos do contrato | `request.started` → pensando, `response.ready` → texto imediato, `speech.started` → falando somente após início real, `speech.ended` → repouso e ação pendente. Saudação uma vez por sessão. | Teste automatizado, independente de WebGL e motor de voz. |
| Entrada do controlador com erros e ordem adversa | Duplicado, evento atrasado de pedido encerrado e versão/payload inválidos sem efeito. Pedido novo ou cancelamento limpa áudio e ação associada. Falha ou timeout restaura estado utilizável. | Testes automatizados com relógio controlado e asserções no estado/efeitos públicos. |
| Adaptador de voz e controles da demo | Com áudio desligado a resposta aparece em texto. Com áudio ligado, apenas uma fala toca. Alerta substitui a reação positiva pendente, sem interromper a fala por padrão. Desativar áudio ou cancelar interrompe a fala e neutraliza o bico. | Teste de integração com adaptador controlável e prova manual com a voz local disponível. |
| Adaptador entre o desktop e o mascote em P4 | Texto livre, proposta cancelada e gravação que falhou produzem zero celebrações. Confirmação válida emite o efeito esperado com identificador opaco. | Testes de integração com dados fictícios e registro dos eventos emitidos. |

O contrato valida o formato. O adaptador verifica origem e confirmação antes de emitir eventos financeiros. O controlador aplica ordem, validade, deduplicação por `eventId` com limite de memória, e vigência por `requestId`. A fila tem no máximo uma reação pendente. O Sr. Cifrão recebe estados para exibição e deixa gravações sob responsabilidade do fluxo existente do app. `ui.preview_action` fica na demo de desenvolvimento. [Contrato de eventos](../contracts/README.md) · [Esquema JSON](../contracts/avatar-event.schema.json) · [Exemplos fictícios](../contracts/example-events.json).

## Matriz de aceite

Os resultados de P0 e da inspeção das propostas são registrados nos respectivos relatórios. Os testes de produção da matriz estão pendentes.

| ID | Fase | Critério de aceite | Como verificar |
|---|---|---|---|
| P0-AMB | P0 | Raiz, versões, Blender em background, hardware, WebGL e disponibilidade de voz identificados com comandos e limitações. | Conferir o relatório de ambiente e os resultados de cada sonda. |
| P0-CON | P0 | Três opções comparáveis em corpo inteiro 3/4, com fundo alpha, silhuetas distintas, cartola, óculos, bengala e um cifrão separado. | Inspecionar PNG RGBA e compor sobre `#F7F8FA` e `#15181E`. |
| ART-01 | P1 | Identidade escolhida registrada, quatro vistas coerentes, oito expressões e poses legíveis em escala de interface. Dourado preserva contraste nos dois temas. | Revisar formas e acessórios lado a lado. Conferir silhueta, recorte e legibilidade. |
| ART-02 | P1 | Malhas e rig editáveis, pesos e morphs funcionais, encaixes estáveis, sem deformação grosseira nas poses extremas. | Inspecionar .blend, isolar morphs, mover controles e testar contato da mão com os props. |
| EXP-01 | P2/P3 | Ambos os GLBs têm todos os clips da fase e os nomes de nós e morphs previstos. Visual, escala e orientação correspondem à referência. | Comparar o inventário do arquivo com o manifest, validar glTF e importar em `GLTFLoader`. |
| ANI-01 | P2 | Loops em repouso, escuta, pensamento e fala sem saltos. One-shots voltam ao estado conversacional vigente. | Repetir cada loop e testar transições de 150–300 ms, ajustadas pela prova visual. |
| ANI-02/03 | P2/P3 | Mãos, carteira, cédula e moeda têm contato coerente. Cifrão independente à esquerda de quem vê, sem cobrir rosto ou chat. Cancelamento restaura props. | Interromper cada ação em momentos diferentes, repetir com frames perdidos e revisar evidências visuais. |
| FSM-01/02 | P2 | Eventos duplicados, atrasados ou fora de ordem têm o tratamento esperado. Fala é única, alertas têm prioridade sobre efeitos positivos pendentes e cancelamento limpa o pedido. | Executar os cenários automatizados pela interface pública do controlador. |
| VOZ-01/02 | P2/P3 | Voz pt-BR inteligível com áudio opt-in, interrupção imediata na demo, bico neutro no fim e texto presente em falha/mute. Meta inicial para o primeiro áudio é até 3 s após o primeiro trecho pronto. | Testar as cinco frases do kit, falha, timeout, nova resposta, mute e cancelamento. Registrar mecanismo, latência observada e qualidade aproximada em P2. |
| WEB-01/02/03 | P2/P4 | Canvas transparente, sem cortar props, chat utilizável com WebGL desligado ou arquivo ausente, controles por teclado e movimento reduzido. | Testar tema claro/escuro, 360×480 e tamanho final, redimensionamento, GLB ausente, preferência do sistema e pausa manual. Confirmar texto e foco. |
| PERF-01/02 | P3/P4 | Perfis atendem às metas abaixo e 20 ciclos de montagem/desmontagem ficam sem crescimento contínuo evidente de recursos. | Registrar GPU, runtime, tamanho da janela, FPS em 60 s, draw calls, memória e peso dos arquivos. Verificar pausa fora da tela e descarte. |
| SEC-01 | P2/P4 | Eventos malformados são rejeitados. A demo funciona com dados fictícios em localhost e o renderizador não recebe segredos nem comandos financeiros. | Rodar casos inválidos, inspecionar payloads e revisar bundle/logs antes de integrar. |
| INT-01/02 | P4 | Apenas confirmação de negócio válida gera reação financeira. Falha da IA ou falta de internet mostra o estado real e mantém a interface local operante. | Exercitar confirmado, proposta, cancelamento, falha de gravação e perda de conexão em ambiente de teste. |

| Meta no PC alvo | Lite, padrão | Full, opcional |
|---|---:|---:|
| Triângulos do personagem e props | ≤ 25.000 | ≤ 80.000 |
| Peso do GLB com texturas | ≤ 5 MB | ≤ 15 MB |
| Atlas | 1024 px | 2048 px |
| Draw calls aproximados | ≤ 20 | ≤ 40 |
| DPR máximo | 1,25 | 1,75 |
| FPS em 60 s de animação | ≥ 30 | ≥ 45 em hardware compatível |

Medir os perfis separadamente tanto em 360×480 quanto no tamanho final. Se o lite ficar abaixo de 30 FPS sustentados, reduzir primeiro DPR ou efeitos e medir de novo. O fallback estático mantém o chat utilizável em máquinas onde a renderização seguir lenta. [Orçamentos e procedimento de desempenho do kit](04-arquitetura-web.md#metas-iniciais-a-aferir-no-pc-do-usuário).

## Plano de assets

| Destino no kit | Conteúdo | Entrega e verificação |
|---|---|---|
| `assets/concepts/` | Três estudos A/B/C em PNG RGBA, prompts e comparação nos dois temas. | Preparação de P1. Origem, prompt e inspeção visual registrados. |
| `assets/concepts/` | Turnaround frente/perfil/costas/3/4, oito expressões — neutro, feliz, pensativo, surpresa, preocupado, orgulho, escuta e explicação — e poses de aceno, fala, caminhada, carteira, moeda, bengala e cifrão. | P1 após escolha. Alinhar bico, olhos, mãos e pés, marcar juntas e pontos de contato. |
| `assets/blender/sr-cifrao.blend` | Mestre editável com malhas, materiais, armature, encaixes, morphs e ações nomeadas. Scripts Python de Blender se usados para reproduzir tarefas. | P1 para rig e testes de pose. P2/P3 para ações. Registrar versão e comando de execução. |
| `assets/textures/` | Atlas e mapas próprios de metais, tecido e demais superfícies quando a geometria/material precisar deles. | P1–P3. Verificar contraste, compatibilidade PBR e limite de resolução de cada perfil. |
| `assets/models/sr-cifrao-lite.glb` e `assets/models/sr-cifrao-full.glb` | Exportações inspecionáveis com ações, skinning, morphs e nós `AvatarRoot`, `DollarSign`, `Cane`, `Wallet`, `Banknote` e `Coin`. | P2/P3. Registrar parâmetros do exportador. Validar com o [glTF Validator da Khronos](https://github.com/KhronosGroup/glTF-Validator) e o [GLTFLoader do Three.js](https://threejs.org/docs/pages/GLTFLoader.html). Consultar as opções de [exportação glTF no Blender](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html) da versão usada. |
| `assets/previews/` | PNG RGBA de repouso para fallback, capturas em claro/escuro e vídeos dos clips quando houver animação. | P1–P3. Medir alpha do PNG e revisar props, poses e recorte nas capturas. |
| `assets/audio/` | Cinco amostras fictícias pt-BR, mapa de visemas e marcas de tempo quando o método for aprovado. | P2/P3. Registrar voz, fonte e direitos. Áudio de conversas reais fica fora do kit. |
| `assets/LICENSES.md`, a partir do [modelo de inventário](../assets/LICENSES-template.md) | Procedência e direitos de modelos, imagens, texturas, vozes e bibliotecas efetivamente usadas. | Preencher ao incorporar cada item. Guardar fonte, versão, permissão de uso/redistribuição e atribuição. [Licença MIT do Three.js existente](../../controle_financeiro/assets/3d/three/LICENSE). |
| `demo/` | Prévia local transparente, controles acessíveis e roteiro de eventos fictícios. | P2. Documentar comando de inicialização e comprovar execução offline com as dependências locais. |

## Riscos a resolver por fase

| Risco | Verificação ou decisão |
|---|---|
| Identidade próxima demais de um personagem conhecido | Na escolha visual, comparar silhueta, formato do bico, óculos, lapelas e cartola. Registrar referências e autoria. A pesquisa de marca do nome permanece pendente para eventual uso comercial. |
| Divergência entre o navegador da demo e o runtime desktop | Medir WebGL, áudio, transparência e desempenho em cada ambiente efetivamente usado. A presença de arquivos Three.js no app comprova disponibilidade desses arquivos, e o relatório de ambiente registra o que foi possível executar. |
| Clips ou morphs ausentes após exportar | Antes de produzir toda a biblioteca, provar um ciclo e uma ação de prop nos dois perfis. Comparar com o manifest e inspecionar bake, skinning e alvos de morph no arquivo carregado. |
| Aparência de ouro se perder em fundos claros/escuros | Compor sobre os dois fundos do briefing, controlar reflexos e usar uma luz de recorte compatível com ambos os temas. |
| Voz local ausente, licença incompatível ou pronúncia inadequada | Testar vozes pt-BR no runtime alvo e offline. Registrar motor e licença de cada voz. Manter leitura em texto e habilitar áudio somente após ação voluntária. |
| Celebração a partir de resposta do modelo ou sinal incerto | Em P4, localizar a confirmação de negócio e associar somente a estados do financeiro. Usar texto, IDs opacos e o mínimo de contexto necessário. A demo usa eventos fictícios. |

## Skills por fase

| Fase | Skills consultadas para guiar o trabalho |
|---|---|
| P0 e preparação de P1 | [Orquestração](../.agents/skills/project-orchestrator/SKILL.md), [estratégia de personagem](../.agents/skills/brand-character-strategy/SKILL.md) e [concept design](../.agents/skills/character-concept-design/SKILL.md). |
| P1 | [Turnaround e expressões](../.agents/skills/character-turnaround-expressions/SKILL.md), [modelagem Blender](../.agents/skills/cartoon-3d-modeling-blender/SKILL.md), [materiais e cores](../.agents/skills/cartoon-materials-and-colors/SKILL.md) e [rig Blender](../.agents/skills/character-rigging-blender/SKILL.md). |
| P2/P3 | [Máquina de estados](../.agents/skills/ai-avatar-state-machine/SKILL.md), [biblioteca de animações](../.agents/skills/character-animation-library/SKILL.md), [ações financeiras](../.agents/skills/financial-actions-animation/SKILL.md), [exportação glTF](../.agents/skills/gltf-export-optimization/SKILL.md), [runtime Three.js](../.agents/skills/threejs-avatar-runtime/SKILL.md) e [fala e lip sync](../.agents/skills/facial-animation-lipsync/SKILL.md). A skill TDD de Matt Pocock orienta a ordem dos testes e da implementação. |
| P4 e revisão das fases | [QA e desempenho](../.agents/skills/character-qa-performance/SKILL.md) e [prompt de validação](../prompts/validacao.md). Registrar arquivos, comando, resultado, pendências e limites observados antes de avançar. |
