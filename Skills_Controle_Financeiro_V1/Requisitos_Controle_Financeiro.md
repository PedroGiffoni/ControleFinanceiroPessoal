# Controle financeiro pessoal local
**Levantamento de requisitos para validação · 22/11/2026**

## 1. Objetivo e diagnóstico
Registrar receitas, despesas e compromissos futuros em um programa local e consultar quanto entrou, quanto saiu, quanto ainda vence e qual é a projeção de fechamento. O arquivo Excel continua sendo o meio de armazenamento proposto para uso individual.

Na comparação das 24 abas das duas versões, apenas Dezembro 26 mudou em valores ou fórmulas. Das 22 linhas com descrição entre 7 e 28, 21 têm data de dezembro e uma tem data de novembro. Há três receitas previstas, 18 despesas com valor e uma parcela sem valor. As colunas de valores recebidos e pagos estão em branco nesse conjunto.

| Conferência da aba Dezembro 26 | Resultado |
|---|---|
| Receitas previstas | R$ 3.570,00 |
| Despesas previstas preenchidas, incluindo a internet de R$ 55,50 | R$ 4.816,55 |
| Movimento previsto com os valores preenchidos | −R$ 1.246,55 |
| Movimento previsto considerando somente datas de dezembro | −R$ 1.191,05 |
| Saldo acumulado exibido na última linha de lançamento (R28) | −R$ 3.547,02 |

Os dois primeiros movimentos são provisórios. Dependem do mês atribuído à internet (B28) e do valor da parcela 3/5 (linha 20). Na linha 11, a saída prevista é R$ 111,00 e a coluna Dívidas indica R$ 188,77. R10, R11 e R27 retomam linhas anteriores e pulam movimentos. O resumo R56 coincide com o movimento previsto da aba, mas a sequência de saldos diverge. Em meses anteriores, há casos de “ok” sem valor realizado e de valor realizado sem “ok”.

## 2. Requisitos funcionais da V1

| ID | Requisito |
|---|---|
| RF01 | Migrar todo o histórico de 2025 e 2026 com prévia, indicação de origem e fila de revisão para linhas suspeitas, incompletas, contraditórias ou ambíguas. |
| RF02 | Abrir no mês vigente com receitas e despesas na mesma lista, próxima à planilha atual. Permitir filtrar todas, só gastos ou só entradas, além de a pagar, pago, a receber e recebido. Mostrar o saldo disponível e a projeção de fechamento. |
| RF03 | Cadastrar compras com nome, descrição, valor, data, forma de pagamento (dinheiro, Pix ou cartão) e parcelamento. Permitir edição e consulta detalhada. |
| RF04 | Cadastrar cartões com dias de fechamento e vencimento. Vincular compras à fatura automaticamente e permitir corrigir data e fatura. Exibir a data da compra como indicação secundária. |
| RF05 | Gerar as parcelas a partir de um único lançamento. Exibir número e quantidade de parcelas e valor total da compra no detalhe. Permitir mover apenas uma parcela ou deslocar as seguintes. |
| RF06 | Registrar pagamentos integrais ou parciais de faturas com data e valor. Atualizar o status das compras da fatura, mostrar saldo pendente e ratear proporcionalmente o principal pago nos relatórios. |
| RF07 | Registrar despesas e receitas recorrentes. Permitir editar o previsto para o mês ou para o mês e os seguintes. Registrar receitas em uma única baixa por ocorrência. |
| RF08 | Permitir ajustar o valor na baixa e informar o motivo da diferença. Apurar juros identificados em relatório. |
| RF09 | Exibir dashboard com barras, pizza e consultas diárias, mensais e anuais. Incluir entradas e saídas, previsto e realizado, essencialidade, categorias, contas da casa, assinaturas, cartões e juros. |
| RF10 | Comparar dois anos lado a lado, com opção pelo mesmo intervalo nos dois anos ou pelo ano completo. Identificar valores futuros como previstos. |
| RF11 | Mostrar descrições, valores e total da próxima fatura por cartão. Permitir filtrar parcelamentos do cartão ou uma compra específica e mostrar total original, saldo em aberto e valor das parcelas da próxima fatura. |
| RF12 | Permitir conversar em português com o Gemini sobre toda a base, inclusive com detalhes dos lançamentos pertinentes à consulta. Na V1, o chat opera em modo de leitura. |
| RF13 | Criar e restaurar cópias de segurança. |

| ID | Requisito não funcional |
|---|---|
| RNF01 | Aplicação local no Windows com abertura automática ao iniciar a sessão. Recomenda-se janela própria e atalho para reabertura manual. |
| RNF02 | Persistência local em XLSX nos bastidores, com identificadores estáveis e proteção contra falha de gravação. |
| RNF03 | Cadastro, importação, filtros e cálculos disponíveis offline. A consulta com IA é opcional. |
| RNF04 | Precisão até o centavo, datas brasileiras e distinções por texto e cor para entradas, saídas e estados de pagamento. |
| RNF05 | Usar o Gemini na modalidade gratuita como no EDU. O aplicativo consulta a base e calcula os valores localmente. Enviar ao Gemini os dados pertinentes à pergunta, inclusive descrições, datas e valores quando necessários. Guardar a credencial fora do XLSX. |

## 3. Entradas, saídas e regras de negócio

**Entradas.** Planilha histórica, saldo de abertura, receitas e despesas previstas, categorias e tags, cadastro de cartões, parcelamentos, recorrências, datas e valores efetivos, motivos de ajuste e perguntas ao Gemini.

**Saídas.** Fluxo de caixa, saldos e projeções, histórico diário de baixas, faturas e parcelamentos, relatórios por período, comparação anual, fila de revisão da migração e respostas do Gemini.

- **Cartão.** Toda compra entra no relatório de despesas na data do vencimento da sua fatura. Uma compra no próprio dia do fechamento entra na fatura atual por padrão. Registrar cada pagamento no dia efetivo, que é quando afeta o saldo disponível. Contabilizar cada desembolso uma vez.
- **Baixa de fatura.** Ao quitar uma fatura, marcar as compras vinculadas como pagas. Durante pagamento parcial, mostrar “Em fatura parcialmente paga” em cada compra. Ratear o principal proporcionalmente para os filtros pago e a pagar. A soma do rateio deve fechar em centavos. Ao mover parcelas vinculadas a faturas com pagamentos, mostrar o impacto no saldo e no rateio antes de confirmar.
- **Juros, multas e descontos.** Diferenciar pagamento parcial de um ajuste de quitação. Identificar o motivo da diferença e registrar os juros separadamente. A parcela de juros deve ficar fora do rateio do principal.
- **Recorrências.** Usar o valor atualizado da conta anterior como previsão, sem juros. Permitir ajustar o valor ao receber a nova cobrança. O cancelamento de assinatura vale a partir do mês vigente. Preservar cobrança já lançada na fatura e registrar estorno quando houver devolução.
- **Classificação.** Toda saída é essencial ou não essencial. Classificações adicionais incluem Lanches/Passeios, Compras, Supermercado, Assinaturas, Educação, Dívidas, Consertos e urgências e Investimento. Contas de casa pode coexistir com Essencial e Assinaturas. Valores com essencialidade diferente entram em lançamentos distintos.
- **Saldo geral.** Usar o fechamento realizado como abertura do mês seguinte. Vencidos continuam visíveis com a data original e entram uma vez na projeção. Baixas afetam o saldo na data efetiva. O previsto de cada receita recorrente é editável.
- **Migração.** Preservar aba, linha e valores de origem. Identificar divergência entre data e aba, valores ausentes ou discordantes, possíveis duplicatas e inconsistências de baixa. Mostrar essas linhas para o usuário decidir antes de consolidá-las. Recalcular os totais a partir dos lançamentos.

## 4. Restrições, dependências e pontos para validação técnica

- A modalidade gratuita do Gemini é o objetivo de integração. Modelo, disponibilidade, cotas e condições de uso são itens de validação técnica. As telas financeiras devem funcionar quando a API estiver indisponível.
- Validar empacotamento para Windows, abertura automática ao iniciar a sessão, salvamento seguro do XLSX e recuperação de cópia de segurança.
- A migração requer confirmação do saldo inicial e das linhas em revisão. Em Dezembro 26, confirmar data da internet (linha 28), valor da parcela 3/5 (linha 20) e diferença entre previsão e categoria Dívidas (linha 11).
- Casos a fechar antes da implementação das regras afetadas: vencimento configurado em dia inexistente no mês, tratamento de mudanças nas datas do cartão e correção que deixe uma fatura com pagamento superior ao novo total.

## 5. Critérios de aceitação

| Cenário | Resultado esperado |
|---|---|
| Entrar no Windows e carregar o mês atual | O aplicativo abre automaticamente e mostra receitas e despesas juntas. Cada filtro exibe apenas o tipo selecionado, mesmo offline. |
| Migrar as 24 abas duas vezes | Todas as abas entram na análise. Dezembro é distinto de novembro. A revisão informa origem, valores e motivo. A segunda importação gera zero duplicatas. |
| Conferir as linhas 7 a 28 de Dezembro 26 | A prévia pela aba mostra R$ 3.570,00 de entradas e R$ 4.816,55 de saídas conhecidas. A internet de R$ 55,50, a parcela sem valor e a divergência em Dívidas seguem para revisão. |
| Comprar R$ 600 em três vezes no dia do fechamento | A primeira parcela entra na fatura atual. Cada fatura recebe R$ 200, com indicadores de 1/3 a 3/3. O detalhe mostra R$ 600 de valor original. |
| Pagar R$ 1.500 de uma fatura de R$ 3.000 com R$ 1.000 de supermercado | A fatura mostra R$ 1.500 em aberto e os itens indicam fatura parcialmente paga. O relatório atribui R$ 500 pagos ao supermercado e R$ 1.000 aos demais gastos. |
| Quitar os R$ 1.500 restantes pagando R$ 1.530 por motivo de juros | Compras vinculadas passam para pagas. O histórico registra R$ 1.530 na data efetiva e o relatório indica R$ 30 de juros. |
| Pagar uma fatura vencida em dezembro no mês de janeiro | As compras aparecem nas despesas pelo vencimento em dezembro. A baixa aparece no histórico de janeiro e reduz o saldo disponível de janeiro uma vez. |
| Atualizar a previsão de energia para R$ 200 e pagar R$ 210 com juros | O mês seguinte parte de R$ 200. O relatório de juros mostra R$ 10. |
| Comparar dois anos | É possível alternar entre mesmo intervalo e anos completos. A visão mostra período, previsto e realizado, e os gráficos refletem os valores da lista filtrada. |
| Perguntar ao Gemini quais assinaturas aumentaram | A resposta usa os dados pertinentes, identifica períodos e valores e coincide com a base local. O chat só consulta. Se a API falhar, o fluxo e os filtros continuam operacionais. |
| Interromper uma gravação | A última versão válida permanece legível. A restauração de backup recupera seus lançamentos e totais. |
