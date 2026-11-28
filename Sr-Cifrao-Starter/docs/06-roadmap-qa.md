# Roadmap, backlog e critérios de aceite
| Fase | Entrega | Saída obrigatória |
|---|---|---|
| P0 | Ambiente e requisitos | Inventário da stack, hardware, voz, Blender; plano e riscos; nenhum dado real |
| P1 | Arte e modelo | Conceito aprovado, turnaround, modelagem, rig, morphs, props e render PNG |
| P2 | MVP animado | Clips P2 em manifest, GLB lite/full, demo com eventos, fallback e fala aproximada |
| P3 | Expansão | Clips P3, lip sync local por marcas, todas expressões e interações |
| P4 | Integração e QA | Integrar ao app sem regressão, medidas de desempenho, documentação e licenças |

## Backlog detalhado
- P0-01 inventariar ambiente; P0-02 localizar entrada de eventos IA; P0-03 revisar licenças e riscos; P0-04 aprovar estratégia de voz.
- P1-01 três concepts; P1-02 selecionar design; P1-03 turnaround/expressões; P1-04 geometria; P1-05 materiais; P1-06 rig e sockets; P1-07 morphs e poses.
- P2-01 testes de máquina de estados; P2-02 clips prioritários; P2-03 exportações e inspeção; P2-04 canvas transparente/demo; P2-05 fala via navegador ou TTS local; P2-06 acessibilidade/fallback.
- P3-01 clips restantes; P3-02 props e sincronização; P3-03 TTS local e lip sync; P3-04 otimizar e registrar benchmarks.
- P4-01 adaptador IA; P4-02 eventos financeiros confirmados; P4-03 testes de regressão; P4-04 empacotar entregáveis e instruções de execução.

## Matriz de testes (todos pendentes)
| ID | Teste | Aceite |
|---|---|---|
| ART-01 | Claro/escuro e 3 ângulos | Ouro e silhueta legíveis; sem chão opaco; identidade consistente |
| ART-02 | Rig e poses extremas | Sem deformação grosseira ou interpenetração visível |
| EXP-01 | Importar lite/full em Three.js | Todos clips previstos para a fase e morphs/nós necessários encontrados |
| ANI-01 | Idle e crossfade | Sem salto visível; volta ao estado de conversa |
| ANI-02 | Carteira e moeda | Contato coerente; props reiniciam após cancelamento |
| ANI-03 | Sifrão | Flutua e reage de forma independente; sem sobrepor rosto/texto |
| FSM-01 | Eventos atrasados/duplicados | Sem fala/efeitos repetidos; requestId antigo ignorado |
| FSM-02 | Fala + alerta + cancelamento | Política de prioridade respeitada; sem dois áudios |
| VOZ-01 | 5 frases pt-BR | Compreensíveis; bico acompanha áudio; silêncio no fim |
| VOZ-02 | Sem voz/erro/cancelamento | Chat funciona; áudio não obrigatório; recuperação correta |
| WEB-01 | Resize/tema/transparência | Sem fundo opaco, sem cortar props nas posições previstas |
| WEB-02 | WebGL indisponível/GLB ausente | Fallback PNG ou texto, sem impedir chat |
| WEB-03 | Teclado/reduced motion | Controles acessíveis e movimentos dispensáveis desativados |
| PERF-01 | 60 s no PC alvo | Medir metas da arquitetura; registrar FPS, peso, draw calls e dispositivo |
| PERF-02 | 20 montagens/desmontagens | Sem crescimento contínuo evidente de recursos |
| SEC-01 | Eventos malformados e segredos | Rejeitar payload inválido, nenhuma chave no bundle, sem alteração de finanças |
| INT-01 | Eventos financeiros falsos/reais | Apenas confirmação de serviço gera efeito de economia/meta |
| INT-02 | App sem internet/IA fora | Demo local funciona; chat mostra estado real sem fingir resposta |

## Definition of done
Cada tarefa inclui arquivo ou asset real, instrução reproduzível, evidência de validação e registro de limitações. Use red-green-refactor para regras testáveis e testes visuais manuais para arte. Não marque testes como aprovados antes de executar. Use branch dedicada `feat/sr-cifrao` se houver repositório e autorização; não publicar dados nem assets sem licença. Revisar com o usuário ao fim de P1 e P2.
