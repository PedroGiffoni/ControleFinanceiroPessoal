from datetime import date

import pytest

from controle_financeiro.cartoes import registrar_compra, registrar_pagamento, salvar_cartao
from controle_financeiro.dados import Abertura, Base, Lancamento
from controle_financeiro.fluxo import (
    Recorrencia,
    adicionar_lancamento,
    adicionar_recorrencia,
    alterar_recorrencia,
    cancelar_recorrencia,
    juros_do_periodo,
    lancamentos_do_periodo,
    lancamentos_mes,
    movimentos_do_periodo,
    registrar_baixa,
    registrar_estorno,
    resumo_mes,
)


def test_saldo_depende_de_baixas_efetivas_e_vencido_so_entra_uma_vez():
    base = Base(abertura=Abertura(date(2026, 1, 1), 100_000))
    conta = adicionar_lancamento(
        base, tipo="Despesa", descricao="Mercado", data=date(2026, 1, 20),
        valor_centavos=12_345, essencial=True,
    )
    vencida = adicionar_lancamento(
        base, tipo="Despesa", descricao="Reparo", data=date(2026, 1, 30),
        valor_centavos=4_321, essencial=True,
    )
    adicionar_lancamento(
        base, tipo="Receita", descricao="Serviço", data=date(2026, 2, 25), valor_centavos=5_600,
    )
    registrar_baixa(base, conta.id, date(2026, 1, 31), 12_345)

    fevereiro = resumo_mes(base, 2026, 2, hoje=date(2026, 2, 10))
    assert fevereiro.saldo_abertura == fevereiro.saldo_disponivel == 87_655
    assert fevereiro.projecao == 88_934
    assert fevereiro.saidas_pendentes == 4_321
    assert fevereiro.saidas_realizadas == 0
    assert lancamentos_mes(base, 2026, 2, hoje=date(2026, 2, 10))[0] == vencida
    assert len(lancamentos_do_periodo(base, date(2026, 2, 1), date(2026, 2, 28))) == 1


def test_baixa_legada_exige_data_efetiva_para_alterar_caixa():
    antigo = Lancamento("antigo", "Despesa", "Conta", date(2026, 1, 29), 4_500, 4_600, "Realizado")
    base = Base(lancamentos=[antigo], abertura=Abertura(date(2026, 1, 1), 10_000))
    janeiro = resumo_mes(base, 2026, 1, hoje=date(2026, 2, 10))
    assert janeiro.saldo_disponivel == janeiro.projecao == 10_000
    assert janeiro.baixas_sem_data == 1

    registrar_baixa(base, antigo.id, date(2026, 2, 1), 4_600)
    assert movimentos_do_periodo(base, date(2026, 1, 1), date(2026, 2, 2)) == [
        (date(2026, 2, 1), 0, 4_600, 0),
    ]
    assert resumo_mes(base, 2026, 1, hoje=date(2026, 2, 10)).saldo_disponivel == 10_000
    assert resumo_mes(base, 2026, 2, hoje=date(2026, 2, 10)).saldo_disponivel == 5_400
    with pytest.raises(ValueError, match="baixa confirmada"):
        registrar_baixa(base, antigo.id, date(2026, 2, 2), 4_600)


def test_recorrencia_preserva_historico_e_revisa_valor_sem_levar_juros():
    base = Base(abertura=Abertura(date(2026, 1, 1), 60_000))
    regra = adicionar_recorrencia(base, Recorrencia(
        "energia", "Despesa", "Energia", date(2026, 1, 1), 31, 18_000,
        categoria="Contas da casa", essencial=True,
    ))
    janeiro = lancamentos_do_periodo(base, date(2026, 1, 1), date(2026, 1, 31))[0]
    registrar_baixa(base, janeiro.id, date(2026, 1, 31), 18_000)
    alterar_recorrencia(base, regra.id, 2026, 2, 20_000, seguintes=True)
    fevereiro = lancamentos_do_periodo(base, date(2026, 2, 1), date(2026, 2, 28))[0]
    assert fevereiro.data == date(2026, 2, 28)
    with pytest.raises(ValueError, match="motivo"):
        registrar_baixa(base, fevereiro.id, date(2026, 2, 28), 21_000, juros_centavos=1_000)
    registrar_baixa(base, fevereiro.id, date(2026, 2, 28), 21_000, "Juros", 1_000)
    assert juros_do_periodo(base, date(2026, 2, 1), date(2026, 2, 28)) == 1_000
    assert resumo_mes(base, 2026, 2, hoje=date(2026, 3, 1)).saidas_realizadas == 21_000

    alterar_recorrencia(base, regra.id, 2026, 4, 17_000)
    registros = lancamentos_do_periodo(base, date(2026, 1, 1), date(2026, 5, 31))
    assert [registro.previsto_centavos for registro in registros] == [18_000, 20_000, 20_000, 17_000, 20_000]
    assert len({registro.id for registro in registros}) == 5

    cancelar_recorrencia(base, regra.id, 2026, 2)
    registros = lancamentos_do_periodo(base, date(2026, 1, 1), date(2026, 5, 31))
    assert [r.realizado_centavos for r in registros if not r.cancelado] == [18_000, 21_000]
    assert resumo_mes(base, 2026, 4, hoje=date(2026, 4, 30)).saidas_pendentes == 0


def test_estorno_preserva_a_baixa_e_registra_devolucao_separada():
    base = Base(abertura=Abertura(date(2026, 1, 1), 35_000))
    despesa = adicionar_lancamento(
        base, tipo="Despesa", descricao="Assinatura", data=date(2026, 1, 20),
        valor_centavos=10_000, essencial=False,
    )
    registrar_baixa(base, despesa.id, date(2026, 1, 20), 10_000)
    registrar_estorno(base, despesa.id, date(2026, 1, 31), 7_500, "Cancelamento")
    assert resumo_mes(base, 2026, 1, hoje=date(2026, 1, 31)).saldo_disponivel == 32_500
    with pytest.raises(ValueError, match="excede"):
        registrar_estorno(base, despesa.id, date(2026, 1, 31), 2_501, "Cancelamento")


def test_fatura_parcial_e_quitacao_posterior_afetam_caixa_nas_datas_efetivas():
    base = salvar_cartao(Base(abertura=Abertura(date(2026, 12, 1), 500_000)), "Cartão", 10, 20)
    id_cartao = base.cartoes[0].id
    for nome, valor in [("Supermercado", 100_000), ("Outros", 200_000)]:
        base = registrar_compra(
            base, cartao_id=id_cartao, descricao=nome, data_compra=date(2026, 12, 10),
            valor_centavos=valor, quantidade_parcelas=1, categoria=nome, essencial=True,
        )
    vencimento = date(2026, 12, 20)
    base = registrar_pagamento(
        base, cartao_id=id_cartao, vencimento=vencimento,
        data_pagamento=date(2026, 12, 22), principal_centavos=150_000,
    )
    despesas = lancamentos_do_periodo(base, vencimento, vencimento)
    assert {item.categoria: item.realizado_centavos for item in despesas} == {"Supermercado": 50_000, "Outros": 100_000}

    base = registrar_pagamento(
        base, cartao_id=id_cartao, vencimento=vencimento, data_pagamento=date(2027, 1, 5),
        principal_centavos=150_000, juros_centavos=3_000, motivo="Juros de atraso",
    )
    dezembro = resumo_mes(base, 2026, 12, hoje=date(2027, 1, 5))
    assert dezembro.saldo_disponivel == 350_000
    assert dezembro.saidas_pendentes == 150_000
    assert dezembro.projecao == 200_000
    janeiro = resumo_mes(base, 2027, 1, hoje=date(2027, 1, 5))
    assert janeiro.saldo_abertura == 350_000
    assert janeiro.saldo_disponivel == janeiro.projecao == 197_000
    assert janeiro.saidas_realizadas == 153_000
    assert juros_do_periodo(base, date(2027, 1, 1), date(2027, 1, 31)) == 3_000
    assert all(item.status == "Pago" for item in lancamentos_mes(base, 2026, 12, hoje=date(2027, 1, 5)))
