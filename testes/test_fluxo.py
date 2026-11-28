from datetime import date

import pytest

from controle_financeiro.cartoes import faturas, registrar_compra, registrar_pagamento, salvar_cartao
from controle_financeiro.dados import Abertura, Base, Lancamento
from controle_financeiro.fluxo import (
    Recorrencia,
    adicionar_lancamento,
    adicionar_recorrencia,
    alterar_recorrencia,
    cancelar_baixa,
    cancelar_recorrencia,
    juros_do_periodo,
    lancamentos_do_periodo,
    lancamentos_mes,
    movimentos_do_periodo,
    registrar_baixa,
    registrar_estorno,
    resumo_mes,
)


@pytest.mark.parametrize("tipo", ["Receita", "Despesa"])
def test_cancelar_baixa_preserva_lancamento_e_permite_corrigir(tipo):
    vencimento = date(2026, 1, 10)
    baixa = date(2026, 1, 11)
    base = Base(lancamentos=[Lancamento("id", tipo, "Exemplo", vencimento, 1000, None, "Previsto")])
    registrar_baixa(base, "id", baixa, 1200, "Teste", 200 if tipo == "Despesa" else 0)
    item = cancelar_baixa(base, "id")
    assert (item.id, item.data, item.previsto_centavos) == ("id", vencimento, 1000)
    assert (item.data_baixa, item.realizado_centavos, item.juros_centavos, item.status) == (None, None, 0, "Previsto")
    assert movimentos_do_periodo(base, vencimento, baixa) == []
    assert registrar_baixa(base, "id", vencimento, 1000).data_baixa == vencimento


def test_cancelar_baixa_importada_sem_data_efetiva():
    vencimento = date(2026, 1, 10)
    base = Base(lancamentos=[
        Lancamento("id", "Despesa", "Importado", vencimento, 1000, 1200, "Realizado", origem="Histórico")
    ])
    item = cancelar_baixa(base, "id")
    assert (item.status, item.previsto_centavos, item.realizado_centavos, item.data) == (
        "Previsto", 1000, None, vencimento,
    )


def test_assinatura_no_cartao_segue_ciclo_e_preserva_fatura_paga(tmp_path):
    from controle_financeiro.dados import Repositorio

    base = salvar_cartao(Base(), "Cartão teste", 18, 25)
    cartao_id = base.cartoes[0].id
    adicionar_recorrencia(base, Recorrencia(
        "assinatura", "Despesa", "Streaming", date(2026, 11, 19), 19, 3200,
        essencial=False, forma="Cartão de crédito", cartao_id=cartao_id,
    ))
    dezembro = date(2026, 12, 25)
    assert not lancamentos_do_periodo(base, date(2026, 11, 1), date(2026, 11, 30))
    item, = lancamentos_do_periodo(base, dezembro, dezembro)
    assert (item.data_compra, item.previsto_centavos) == (date(2026, 11, 19), 3200)
    paga = registrar_pagamento(base, cartao_id=cartao_id, vencimento=dezembro,
                               data_pagamento=dezembro, principal_centavos=3200)
    alterar_recorrencia(paga, "assinatura", 2026, 12, 4000, seguintes=True)
    janeiro = date(2027, 1, 25)
    assert [f.total_centavos for f in faturas(paga, horizonte=janeiro) if f.vencimento <= janeiro] == [3200, 4000]
    cancelar_recorrencia(paga, "assinatura", 2026, 12)
    assert not lancamentos_do_periodo(paga, janeiro, janeiro)
    registro, = lancamentos_do_periodo(paga, dezembro, dezembro)
    assert registro.realizado_centavos == 3200
    repo = Repositorio(tmp_path / "assinatura.xlsx")
    repo.salvar(paga)
    assert repo.carregar() == paga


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
