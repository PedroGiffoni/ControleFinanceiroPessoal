# Instruções de projeto — Sr. Cifrão
- Leia `README.md`, `docs/01-personagem.md`, `docs/04-arquitetura-web.md`, `docs/06-roadmap-qa.md` e `contracts/animation-manifest.json` antes de implementar.
- Use `.agents/skills/project-orchestrator/SKILL.md` para selecionar as skills por fase. Se a descoberta automática não funcionar, leia o arquivo diretamente. Não instale ferramentas nem execute downloads grandes sem informar e obter autorização quando necessária.
- Preserve o aplicativo financeiro existente, seus dados, stack, tema claro/escuro e funcionalidades. Comece em demo isolada; use dados fictícios. Não faça migrações nem altere banco de dados sem autorização.
- Adote testes primeiro para lógica de eventos, transições, cancelamento e falhas; se disponíveis, use as skills Matt Pocock pertinentes (TDD, levantamento de requisitos, arquitetura). Não trate sua instalação como garantida.
- Não trate um render raster como modelo articulado. O modelo final precisa de geometria, rig, morph targets, ações e exportação inspecionável. Identifique protótipos como placeholders.
- Use Blender, Three.js, ferramentas locais gratuitas; mantenha credenciais no backend. Não clone voz de ator conhecido. O personagem tem identidade própria.
- Entregue arquivos completos, comandos reproduzíveis, evidências de teste, limitações, critérios não atendidos e próximo passo. Não declare sucesso sem teste. Nunca publique ou faça push sem solicitação.
- Controle de movimento e áudio deve ser acessível e desligável. O chat precisa funcionar sem 3D e sem voz.
