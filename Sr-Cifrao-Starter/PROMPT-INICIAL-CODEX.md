# Prompt inicial
Atue como diretor de arte 3D, especialista Blender e engenheiro frontend. Vamos desenvolver o Sr. Cifrão, mascote de uma aplicação financeira web local. Use AGENTS.md, os documentos em docs/, os contratos em contracts/ e as skills de .agents/skills/; se necessário, leia os arquivos de skill explicitamente. Use as skills Matt Pocock disponíveis quando forem úteis à engenharia, especialmente requisitos e TDD.

**Nesta primeira rodada, execute apenas a fase P0 e prepare P1.** Inspecione o ambiente e o repositório, se presente: stack, versão do Node/Python, Blender (inclusive execução em background), suporte WebGL, hardware e disponibilidade de TTS local pt-BR. Não instale, não sobrescreva e não migre nada sem autorização. Confirme a raiz correta e registre os achados em `docs/environment-report.md`. Se a aplicação não estiver acessível, trabalhe em projeto separado. Identifique como os estados da API financeira chegam ao frontend sem acessar dados pessoais desnecessários.

Leia o briefing e produza um plano de implementação por tarefas, matriz de critérios de aceite e plano de assets. Prepare as três propostas de arte descritas em `prompts/concept-art.md`; se não tiver geração de imagens, entregue prompts e explique a limitação, sem inventar renders. Não comece a modelagem final antes da escolha visual. Uma maquete procedural simples é permitida se rotulada e se não substituir a aprovação da arte.

Após aprovação das propostas, avance incrementalmente: modelagem Blender por scripts Python reproduzíveis quando útil, rig, animações, exportações GLB leve/completa, demo isolada, voz local e integração. Use a versão leve por padrão. Garanta fallback estático/textual, áudio desligado até o clique, modo movimento reduzido, cancelamento de fala e proteção de dados.

Não use API paga como requisito. Preserve o provedor de IA existente; a API Gemini pode ser usada se configurada, sem presumir cotas gratuitas ou funcionamento offline. A IA continua respondendo em texto mesmo sem TTS ou 3D. Não deixe a IA executar movimentações financeiras.

Ao terminar a rodada, entregue: relatório de ambiente, arquivos completos criados, decisões e riscos, evidências de testes executados e perguntas apenas sobre bloqueios reais. Não afirme ter construído arquivos que não existem.
