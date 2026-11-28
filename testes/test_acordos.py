from datetime import date

import pytest

from controle_financeiro.acordos import criar_acordo, parcelas_acordo
from controle_financeiro.cartoes import faturas, ratear_principal, registrar_compra, registrar_pagamento, salvar_cartao
from controle_financeiro.dados import Base, Repositorio
from controle_financeiro.dashboard import calcular_totais, juros, juros_previstos
from controle_financeiro.fluxo import lancamentos_do_periodo, pendencias_gerais, registrar_baixa


def test_acordo_preserva_rateio_e_nao_duplica_faturas(tmp_path):
    base = salvar_cartao(Base(), "Cartão A", 18, 25)
    base = salvar_cartao(base, "Cartão B", 18, 25)
    primeiro, segundo = (item.id for item in base.cartoes)
    jan, fev = date(2020, 1, 25), date(2020, 2, 25)
    for cartao, compra, valor in (
        (primeiro, date(2020, 1, 10), 40000),
        (primeiro, date(2020, 1, 12), 40000),
        (segundo, date(2020, 2, 10), 70000),
    ):
        base = registrar_compra(base, cartao_id=cartao, descricao="Compra", data_compra=compra,
                               valor_centavos=valor, quantidade_parcelas=1)
    base = registrar_pagamento(base, cartao_id=primeiro, vencimento=jan, data_pagamento=jan,
                                principal_centavos=20000)
    saldo_anterior, = [f for f in faturas(base) if f.vencimento == jan]
    rateio_anterior = ratear_principal(saldo_anterior)
    inicio = date(2020, 3, 1)
    nova = criar_acordo(base, nome="Acordo", data=inicio, selecao={
        base.parcelas[0].id: 30000, base.parcelas[2].id: 70000,
    }, juros=50000, encargos=0, desconto=0, quantidade=10, primeiro=inicio)
    fatura_jan, fatura_fev = faturas(nova)
    assert (fatura_jan.saldo_centavos, fatura_fev.saldo_centavos) == (30000, 0)
    assert ratear_principal(fatura_jan) == rateio_anterior
    assert pendencias_gerais(nova, inicio) == (0, 180000)
    assert all((p.principal_centavos, p.juros_centavos, p.total_centavos) == (10000, 5000, 15000)
               for p in nova.parcelas_acordo)
    historico = lancamentos_do_periodo(nova, jan, fev)
    assert calcular_totais(historico).saidas_previstas == 50000
    assert calcular_totais(historico).saidas_realizadas == 20000
    assert {item.status for item in historico} >= {"Renegociada", "Em fatura parcialmente paga"}
    pagamento = date(2020, 4, 2)
    parcela = nova.parcelas_acordo[0]
    baixa = registrar_baixa(nova, parcela.id, pagamento, 15000)
    assert baixa.juros_centavos == 5000
    assert [j.centavos for j in juros(nova, pagamento, pagamento)] == [5000]
    assert [j.centavos for j in juros_previstos(nova, inicio, inicio)] == [5000]
    quitada = registrar_pagamento(nova, cartao_id=primeiro, vencimento=jan, data_pagamento=inicio,
                                  principal_centavos=30000)
    assert ratear_principal(faturas(quitada)[0]) == {
        base.parcelas[0].id: 10000, base.parcelas[1].id: 40000,
    }
    with pytest.raises(ValueError, match="não tem saldo"):
        criar_acordo(quitada, nome="Duplicado", data=inicio, selecao={base.parcelas[0].id: 1},
                    juros=0, encargos=0, desconto=0, quantidade=1, primeiro=inicio)
    repo = Repositorio(tmp_path / "acordos.xlsx")
    repo.salvar(quitada)
    assert repo.carregar() == quitada


def test_parcelas_distribuem_centavos_de_todos_os_componentes():
    parcelas = parcelas_acordo(100001, 50001, 3, 7, 10, date(2020, 1, 31))
    assert parcelas[1][0] == date(2020, 2, 29)
    itens = [item for _, item in parcelas]
    assert max(p.total_centavos for p in itens) - min(p.total_centavos for p in itens) <= 1
    assert [sum(getattr(p, campo) for p in itens) for campo in (
        "principal_centavos", "juros_centavos", "encargos_centavos", "desconto_centavos",
    )] == [100001, 50001, 3, 7]
