# Sr. Cifrão | Kit de pré-produção v1.0
Mascote cartoon 3D para aplicação financeira web local, com voz em português brasileiro, acessórios animados e fundo transparente.

## Comece aqui
1. Extraia esta pasta dentro de uma área de trabalho local, sem sobrescrever arquivos da aplicação existente.
2. Abra a pasta no VS Code. Abra o terminal e execute `codex` se já estiver instalado.
3. Cole o conteúdo de `PROMPT-INICIAL-CODEX.md`. O agente deve ler `AGENTS.md` e os documentos indicados antes de editar.
4. Se trabalhar diretamente no repositório financeiro, copie a documentação para uma subpasta `mascot/` e adapte o caminho no prompt; combine as instruções AGENTS.md existentes, sem substituí-las. As skills podem ficar na raiz do projeto em `.agents/skills/` ou ser lidas explicitamente pelos caminhos fornecidos.
5. Primeiro valide conceito visual; depois crie modelo e rig, demo isolada e integração incremental.

## Conteúdo
- `docs/01-personagem.md`: identidade e direção de arte.
- `docs/02-arte-e-producao.md`: referências a produzir, modelagem e rig.
- `docs/03-animacoes.md`: estados, clips, objetos e prioridades.
- `docs/04-arquitetura-web.md`: renderização, eventos, integração e desempenho.
- `docs/05-voz-e-ia.md`: TTS, lip sync, privacidade e personalidade.
- `docs/06-roadmap-qa.md`: backlog, critérios de aceitação e testes.
- `docs/07-fontes.md`: documentação técnica oficial e licenças a conferir.
- `contracts/`: catálogo de clips, contrato de eventos e exemplos.
- `prompts/`: briefs de concept art e validação.
- `.agents/skills/`: 14 skills reutilizáveis com instruções específicas.
- `assets/`: destinos dos arquivos a produzir, não contém modelos prontos.

## Escopo real da entrega
Este kit é documentação, contratos e instruções de produção. Não contém modelo GLB/BLEND, arte renderizada, áudio, aplicativo implementado ou animações já produzidas. O hardware, sistema, stack da aplicação e a voz disponível ainda precisam ser verificados. Nenhuma meta de desempenho foi medida. Ferramentas locais propostas não exigem assinatura, mas Codex e a API de IA dependem das condições de acesso do usuário. Não usar serviços pagos como requisito.
