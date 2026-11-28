# Biblioteca de animações
As durações são alvos, não clips já existentes. `contracts/animation-manifest.json` é a lista canônica.

| Clip | Modo | Fase | Ação | Alvo (s) |
|---|---|---|---|---:|
| idle | loop | P2 | Respirar, piscar, bengala em repouso | 3.0 |
| greeting | once | P2 | Acenar e sorrir | 2 |
| listening | loop | P2 | Inclinar cabeça, olhar usuário | 3 |
| thinking | loop | P2 | Mão no queixo, olhar lateral | 3 |
| speaking | loop | P2 | Gestos suaves; boca controlada por TTS | 3 |
| explaining | once | P3 | Apontar com gesto didático | 3 |
| success | once | P2 | Sorriso e aprovação | 2 |
| warning | once | P2 | Expressão atenta sem assustar | 2 |
| celebrate | once | P2 | Comemorar conquista confirmada | 3 |
| save_money | once | P2 | Abrir carteira, guardar cédula, fechar | 4 |
| throw_coin | once | P2 | Lançar moeda para perto do sifrão | 3 |
| interact_dollar | once | P2 | Apresentar ou tocar sifrão | 3 |
| show_coin | once | P3 | Exibir moeda na mão | 3 |
| withdraw_money | once | P3 | Retirar cédula da carteira | 3 |
| walk | loop | P3 | Caminhar no lugar | 2 |
| run | loop | P3 | Corrida curta caricata no lugar | 1.5 |
| enter | once | P3 | Entrar na área do mascote | 2 |
| exit | once | P3 | Sair da área do mascote | 2 |
| turn | once | P3 | Giro elegante | 2 |
| goodbye | once | P3 | Aceno de despedida | 2 |
| error_light | once | P2 | Expressão neutra de falha | 2 |

## Sifrão e props
- Sifrão em idle flutua discretamente e gira em ângulo limitado. `interact_dollar`: aproxima-se da mão, reage com pequeno salto e retorna. Em sucesso, brilho moderado; em warning, reduz movimento sem piscar em vermelho. Sem duplicar `$` no modelo.
- `save_money`: carteira abre, cédula passa da mão ao interior, torna-se invisível no ponto de guarda, carteira fecha; timeline inicial 0–1, 1–2.5, 2.5–4 s. Validar contato e oclusão.
- `throw_coin`: moeda sai da mão em aproximadamente 0,9 s, arco previsível até 1,8 s, recolhida/desaparece em 2,4 s; usar pool de no máximo 6 moedas. Sem física pesada ou colisões reais obrigatórias.
- Animações de prop sincronizadas via tracks GLB quando possível; marcadores temporais externos somente para efeitos não exportáveis. Runtime deve cruzar tempos mesmo com frames perdidos; resetar props em cancelamento. Não deixar Blender e runtime escreverem no mesmo nó ao mesmo tempo.
- Fala: mixer corporal sem trilhas concorrentes de boca; controlador facial atualiza visemas pelo relógio do áudio. Piscar e expressões podem coexistir se pesos limitados.

## Prioridades
Estado da conversa (idle/listening/thinking/speaking) é contínuo; one-shots financeiros não interrompem fala por padrão. Uma fila de 1 ação pendente, deduplicada por eventId. `warning` e `error_light` substituem feedback positivo ainda não tocado; cancelar a solicitação encerra áudio, limpa fila da solicitação e retorna estado adequado. Ações sem clip usam gesto simples ou texto. Transições de 150–300 ms ajustáveis. Ao ocultar canvas, pausar render; se áudio continuar por opção explícita, retomar visemas no tempo atual.
