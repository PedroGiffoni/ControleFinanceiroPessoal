# Plano de implementação da V1
## Controle financeiro pessoal para Windows

**Objetivo.** Substituir o uso cotidiano da planilha por um aplicativo local que abre no mês atual, permite controlar receitas, despesas, cartões e recorrências e oferece consultas pelo Gemini. O XLSX operacional fica em segundo plano. A implementação começa após a validação do plano.

## Arquitetura proposta

| Parte | Escolha proposta |
|---|---|
| Desktop | Python e PySide6, com janela nativa e navegação por páginas. |
| Dados | openpyxl para ler o histórico e persistir o XLSX operacional. Separar acesso a arquivos das regras financeiras. |
| Valores | Centavos inteiros internamente. Datas de compra, vencimento e pagamento guardadas em campos distintos. |
| Gráficos | Qt Charts como primeira opção. Validar distribuição, contraste, redimensionamento e desempenho na prova técnica. |
| IA | SDK do Gemini com consultas locais controladas. Credencial armazenada no cofre de credenciais do Windows. Avaliar modelo e condições da modalidade gratuita antes de ativar. |
| Distribuição | Executável empacotado com PyInstaller, instalador por usuário e atalho de inicialização na sessão. Dados e preferências em diretório separado do executável. |

### Estrutura dos dados

- **Lançamentos** guardam identificador, tipo, descrição, valor previsto, vencimento, data da compra, forma de pagamento, categoria, essencialidade e tags.
- **Cartões, faturas e parcelas** guardam vínculos e datas por ciclo. As parcelas mantêm o vínculo com a compra original para mostrar total contratado, saldo e próxima cobrança.
- **Baixas e ajustes** guardam data efetiva, valor, principal, juros, multa, desconto e motivo conforme aplicável. Pagamentos parciais de fatura são eventos distintos.
- **Recorrências** guardam regra e vigência. Ocorrências podem ter valores próprios. O próximo valor-base considera a cobrança revisada e exclui juros.
- **Migração** guarda origem, identificadores de importação e decisões de revisão. **Configurações** guardam saldo de abertura e versão da estrutura. Tema e inicialização são preferências locais.

Cada gravação gera um arquivo temporário, valida as tabelas e substitui o XLSX operacional. Se houver falha ou bloqueio, preservar a última versão legível e informar o motivo. Usar uma instância de gravação, cópias de segurança e restauração testada. O XLSX histórico é fonte de importação e permanece disponível para conferência.

## Telas e identidade visual

| Tela | Conteúdo e ações |
|---|---|
| Fluxo de caixa | Mês atual, saldo disponível e projeção, lista cronológica conjunta, filtros Todos, Gastos e Entradas e filtros de situação. Acesso à visão diária e ao detalhe do lançamento. |
| Lançamentos e recorrências | Cadastro e edição. Confirmar baixa ou ajustar valor com motivo. Alterar uma ocorrência ou também as seguintes. Identificar contas da casa e assinaturas. |
| Cartões | Cadastro, próxima fatura com itens, pagamentos, saldo em aberto, histórico e parcelamentos filtráveis. |
| Dashboard | Barras para evolução e comparação. Pizza para composição por categoria com legenda e valores. Visões diária, mensal e anual. Comparar o mesmo intervalo entre anos ou anos completos e identificar valores previstos. |
| Gemini | Chat em português com período, filtros e resultado verificável no painel. |
| Importação e configurações | Prévia, fila de revisão, saldo inicial, cópia de segurança, restauração e preferências. |

**Temas claro e escuro em um toque.** Colocar um botão sol/lua sempre visível na barra superior, acionável por clique, toque ou teclado. Trocar imediatamente toda a interface, incluindo gráficos, tabelas, formulários, alertas e chat. Preservar tela, filtros, rolagem e formulários em edição. Gravar a escolha para a próxima abertura. Proposta para o primeiro uso: seguir o tema do Windows até a primeira escolha manual.

**Paleta derivada dos prints.** As amostras aproximadas da referência são grafite azulado `#0A0D12`, azul profundo `#1D3146`, azul aço `#344D62`, azul médio `#587A9D` e azul gelo `#93BFE2`. A família fria orienta os dois temas. Os demais tons abaixo são adaptações para a interface do aplicativo.

| Uso | Escuro | Claro |
|---|---|---|
| Fundo | `#0A0D12` | `#F3F7FB` |
| Painéis e formulários | `#111B26` | `#FFFFFF` |
| Seleção e realce suave | `#1D3146` | `#E1EDF8` |
| Bordas decorativas | `#344D62` | `#C5D5E4` |
| Ação principal e foco | `#93BFE2` | `#24577F` |
| Texto sobre ação principal | `#0A0D12` | `#FFFFFF` |
| Texto principal | `#EEF4FA` | `#132535` |
| Texto secundário | `#A8B9CA` | `#486074` |

Aplicar o azul de destaque ao foco, à navegação ativa e às principais ações. Usar sinais, texto e legenda junto com as cores para distinguir entradas, saídas, vencidos e valores pagos. Validar contrastes de texto, foco, controles e séries em cada tema. Reservar gradiente azul profundo para os cartões de resumo e usar superfícies sólidas nas listas, formulários e chat.

**Movimento opcional derivado da referência.** Na etapa visual, avaliar entrada suave de cartões e contagem breve nos indicadores em transições do dashboard, com o valor final acessível imediatamente. A lista financeira mantém rolagem contínua e as animações respeitam a preferência por movimento reduzido.

## Ordem de implementação

| Etapa | Trabalho | Entrega verificável |
|---|---|---|
| 1. Prova técnica | Abrir janela, salvar e restaurar XLSX com dados fictícios, testar abertura automática e empacotamento no Windows. Preparar componentes e alternância de tema. | Executável abre localmente e reabre com o tema escolhido. Arquivo válido sobrevive a uma gravação interrompida. |
| 2. Núcleo financeiro | Implementar lançamentos, categorias, baixas, saldo inicial, projeção e recorrências. Criar testes de datas, saldos e centavos. | Lista mensal e visão diária funcionam offline. A abertura do próximo mês reproduz o fechamento realizado. |
| 3. Cartões | Implementar cálculo de ciclo, compras parceladas, mudança de fatura, pagamentos parciais, rateio e ajustes. | Compra de R$ 600 em 3 vezes gera três parcelas de R$ 200. Fatura parcialmente paga exibe saldo e rateio reconciliados. |
| 4. Migração | Ler as 24 abas e mapear por cabeçalho. Gerar prévia e fila de revisão com origem, motivo e valores. Conferir reconciliação e repetição da importação antes de consolidar. | Histórico de 2025 e 2026 disponível. Reimportar a mesma fonte gera zero duplicatas. Exceções permanecem rastreáveis. |
| 5. Dashboard | Criar agregações sobre o mesmo núcleo que alimenta o fluxo. Implementar gráficos, detalhes por categoria e cartão e comparação anual nos dois modos. Aplicar a paleta e validar os contrastes dos temas. | Os totais dos gráficos coincidem com os lançamentos filtrados. Temas funcionam em todos os estados da interface. |
| 6. Gemini | Implementar consultas de leitura por período, categorias, faturas e lançamentos. Validar parâmetros, calcular localmente e enviar os detalhes pertinentes. Tratar indisponibilidade e limites. | Uma pergunta e seu seguimento retornam números reproduzíveis pelo painel. O chat somente consulta e a interface principal funciona offline. |
| 7. Homologação | Testar com cópia do histórico, comparar com a planilha e validar no Windows. Empacotar instruções curtas de instalação, backup e atualização. | Instalação limpa abre na sessão. Atualizar o aplicativo preserva dados e preferências. Backup restaurado reproduz saldos e registros. |

## Cenários de homologação prioritários

| Cenário | Resultado esperado |
|---|---|
| Compra feita no dia do fechamento | Entra na fatura atual por padrão. A data e a fatura podem ser corrigidas. |
| Fatura de R$ 3.000 com R$ 1.000 de supermercado paga em R$ 1.500 | Cada compra indica fatura parcialmente paga. Os relatórios atribuem R$ 500 ao supermercado e R$ 1.000 às demais compras. |
| Segunda baixa de R$ 1.530, sendo R$ 30 de juros | A fatura é quitada e o relatório de juros apresenta R$ 30. O saldo disponível registra cada saída em sua data efetiva. |
| Conta revisada para R$ 200 e paga por R$ 210 | A previsão seguinte parte de R$ 200 e o relatório mostra R$ 10 de juros. |
| Linha ambígua no histórico | A importação informa aba, linha, valor original e motivo. A internet de R$ 55,50 com data de novembro na aba de dezembro aparece na revisão. |
| Trocar tema durante uma consulta | A tela, os filtros e o conteúdo são preservados. Todos os elementos mudam em um acionamento e a preferência reaparece após reiniciar. |
| Comparar dois anos | Mesmo intervalo e anos completos estão disponíveis. As séries identificam previsto e realizado. |

## Decisões que afetam etapas específicas

| Ponto em aberto | Proposta a validar | Etapa afetada |
|---|---|---|
| Saldo inicial | Informar valor e data de referência na migração. | Consolidação do histórico |
| Vencimento em dia ausente no mês | Usar o último dia do mês e manter o dia nominal cadastrado para os demais ciclos. | Cartões |
| Mudança de fechamento ou vencimento | Aplicar a partir de um ciclo escolhido e preservar faturas já quitadas. | Cartões |
| Correção produz valor pago acima da fatura | Exibir a diferença e pedir como tratar o excedente antes de consolidar a mudança. | Cartões |

**Referência de escopo.** [Requisitos_Controle_Financeiro.md](https://chatgpt.com/library?file_id=libfile_5c891a944b0481918342492500d007ba&account_id=personal)

**Referência visual.** [Reel indicado por Pedro](https://www.instagram.com/reel/Df6_jU-h7Yq/)
