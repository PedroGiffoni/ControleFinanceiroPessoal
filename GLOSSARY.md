# Conta Certa

Vocabulário do controle financeiro pessoal, da programação de receitas e despesas à conferência de pagamentos, faturas e acordos.

## Fluxo de caixa

**Lançamento**

Registro de uma receita ou despesa com descrição, vencimento e valores previsto e realizado, quando conhecidos.

**Valor previsto**

Valor esperado de um **Lançamento**. Em uma dívida renegociada, a parcela coberta pelo acordo é descontada do previsto que ainda conta no fluxo.

**Valor realizado**

Valor efetivamente recebido ou pago. Uma importação histórica pode conter esse valor mesmo quando a data efetiva ainda precisa ser conferida.

**Baixa**

Registro do recebimento ou pagamento de um **Lançamento**, com valor e data efetiva. Cancelar uma baixa corrige o registro do pagamento ou recebimento; cancelar um lançamento altera a situação do compromisso em si.

**Vencimento**

Data prevista para pagar ou receber. A **Data da baixa** indica quando o movimento ocorreu.

**Data da baixa**

Data efetiva do pagamento ou recebimento registrado pela **Baixa**.

**Saldo inicial**

Valor em caixa imediatamente antes dos movimentos de uma data de referência.

**Saldo atual**

Indicador da aba Lançamentos que soma as receitas realizadas e desconta as despesas realizadas de todo o histórico registrado.

**Saldo anterior**

Resultado acumulado de receitas e despesas realizadas antes do mês selecionado, conforme a visão por vencimento ou por data da baixa.

**Saldo previsto**

Receitas previstas menos despesas previstas no período selecionado. A estimativa acumulada do dinheiro em caixa pertence ao **Caixa projetado**.

**Saldo realizado**

**Saldo anterior** mais receitas realizadas, menos despesas realizadas no recorte selecionado.

**Saldo disponível**

**Saldo inicial** ajustado pelas entradas e saídas efetivas até a data de corte. É a referência usada nas consultas de saldo do AnotaBot.

**Caixa projetado**

Estimativa do valor em caixa a cada dia, considerando o **Saldo inicial**, os movimentos efetivos e os recebimentos e pagamentos ainda esperados.

## Cartão e renegociação

**Data da compra**

Dia em que a compra ocorreu. O histórico mantém essa data, mesmo quando a compra entra em uma **Fatura** de outro mês.

**Fechamento**

Data que determina o ciclo da compra. Uma compra feita depois do fechamento passa para o ciclo seguinte.

**Fatura**

Conjunto das parcelas de um cartão que vencem na mesma data. Seu saldo em aberto pode ser reduzido por pagamentos ou por valores cobertos em um **Acordo de renegociação**.

**Acordo de renegociação**

Novo compromisso de pagamento que reúne valores em aberto de faturas, compras ou despesas históricas. Os registros originais permanecem consultáveis.

**Valor renegociado**

Parte do saldo original assumida pelo **Acordo de renegociação**. Essa parte sai do total em aberto da dívida original.

**Principal do acordo**

Soma dos valores renegociados. O total a pagar no acordo soma ao principal os juros e encargos e deduz os descontos.

**Juros do acordo**

Custo financeiro distribuído entre as novas parcelas. No dashboard, os juros previstos seguem o vencimento e os realizados seguem a **Data da baixa**.
