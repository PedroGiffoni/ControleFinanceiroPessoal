# Arquitetura web local
## Decisão proposta
Manter framework existente. Three.js puro é a opção base; usar React Three Fiber apenas se a aplicação já adotar React e houver vantagem. Demo independente com dados fictícios antes de integrar. Instalar dependências localmente com lockfile; não usar CDN como requisito para execução offline. Servir por localhost, não `file://`.

```mermaid
flowchart LR
  U[Chat e controles DOM] --> B[Backend financeiro existente]
  B --> L[Adaptador da IA existente]
  L --> B
  B --> U
  U --> S[Controlador de estados e eventos]
  S --> R[Three.js / GLTFLoader / AnimationMixer]
  U --> T[Adaptador de voz local]
  T --> A[Áudio e marcas de tempo]
  A --> R
  S --> F[Fallback PNG ou texto]
```

## Componentes (nomes sugeridos)
- `AvatarPanel`: canvas, texto de status, botões de voz, pausa, qualidade; sem bloqueio do chat.
- `AvatarController`: estado de conversa, fila de one-shots e prioridade, requestId/eventId, cancelamento e timeouts; testável sem WebGL.
- `AvatarRenderer`: scene/camera/luzes, GLTFLoader, AnimationMixer, crossfade, resize, disposal; câmera estável e composição sem corte.
- `PropController`: sifrão, carteira e moedas; só controla propriedades sem conflito com clips.
- `SpeechAdapter`: TTS, áudio e visemas, fallback. `AiEventAdapter`: traduz eventos confiáveis do aplicativo para contrato; não interpreta texto livre como ordem.
- `QualityManager`: perfis lite/full, observação de visibilidade, redução de movimento e qualidade adaptativa.

## Transparência e integração
`new THREE.WebGLRenderer({alpha:true, antialias:true})`; clear alpha 0, `scene.background = null`, canvas CSS transparente. Luz ambiente/recorte e ambiente HDR local licenciado opcional, sem fundo desenhado. Posicionar em área reservada, sem interceptar clique do chat; adaptar portrait/desktop e ambos os temas. Exibir texto de status fora do canvas; controles teclado/touch com rótulos. `prefers-reduced-motion` desliga flutuação contínua, moedas e deslocamentos não essenciais; resposta textual permanece. Botões independentes para ocultar mascote, pausar movimento e ligar/desligar áudio. Nada de microfone obrigatório.

## Fluxo e segurança
Solicitação do usuário -> `request.started` -> `thinking`; texto chega -> `response.ready`; áudio realmente começa -> `speech.started`; fim/cancelamento -> estado apropriado. Resultados financeiros só disparam animação após confirmação de serviço de negócio. Eventos inválidos não executam comandos, não alteram dados. JSON Schema valida envelope e payload; adaptador ignora eventos atrasados de requestId encerrado; eventId deduplicado com cache limitado. Chaves no servidor, logs sem valores sensíveis, escopo mínimo da API. Endpoint de voz local limitado a loopback, origem permitida, tamanho de texto e timeout; não usar caminho de arquivo ou comando vindo da IA.

## Metas iniciais (a aferir no PC do usuário)
| Métrica | Lite (padrão) | Full |
|---|---:|---:|
| Triângulos personagem+props | até 25 mil | até 80 mil |
| GLB com texturas | até 5 MB | até 15 MB |
| Resolução textura atlas | 1024 | 2048 |
| Draw calls aproximados | até 20 | até 40 |
| DPR máximo | 1.25 | 1.75 |
| FPS durante animação | >=30 | >=45 em hardware compatível |

Medir em janela 360×480 e em tamanho final, 60 s de animações, navegador/hardware anotados. Meta adicional: chat responsivo, sem crescimento contínuo de memória após 20 montagens/desmontagens. Se <30 FPS sustentados no lite, reduzir DPR, efeitos, frame rate alvo ou trocar para PNG. Pausar canvas fora da tela (IntersectionObserver) e ao ocultar aba; liberar geometrias, materiais, texturas, mixer, listeners, URL de áudio e renderer na desmontagem. Lazy-load 3D; carregar PNG imediato. Não carregar full/lite simultaneamente; medir custo real de compressão antes de adicionar Draco/Meshopt e hospedar decoders localmente se usados.
