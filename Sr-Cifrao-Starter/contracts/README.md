# Contratos planejados
Validar o envelope pelo schema JSON e aplicar controles de origem, autorização e ordem fora do schema. Exemplos são fictícios, não representam integração real. `ui.preview_action` só disponível na demo de desenvolvimento, não na interface financeira em produção.

| Evento | Comportamento |
|---|---|
| request.started | thinking, cancela fala anterior |
| response.ready | exibe texto, aguarda áudio apenas se habilitado; caso contrário idle |
| speech.started | speaking quando áudio começa |
| speech.ended | idle, drena ação pendente |
| request.cancelled | cancela áudio e fila associada, idle |
| request.failed | error_light, fallback idle |
| ui.greet / ui.listen / ui.idle / ui.goodbye | greeting / listening / idle / goodbye |
| finance.savings_confirmed | save_money |
| finance.goal_reached | celebrate; throw_coin opcional após, não concorrente |
| finance.warning | warning |
| ui.preview_action | clip permitido pelo manifest, apenas demo |

Ações one-shot voltam ao estado conversacional vigente. Validar confirmação financeira no backend; `confirmationId` isolado não é prova de autorização. Limitar eventos, deduplicar, rejeitar requestIds expirados, limpar áudio/props em cancelamento e tratar missing clip sem erro fatal.
