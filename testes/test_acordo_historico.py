from datetime import date

from controle_financeiro.acordos import criar_acordo, origens_historicas
from controle_financeiro.dados import Base, Lancamento, Repositorio
from controle_financeiro.fluxo import pendencias_gerais


def test_acordo_importado_preserva_datas_e_remove_principal_do_aberto(tmp_path):
    janeiro = date(2026, 1, 15)
    marco = date(2026, 3, 10)
    acordo = date(2026, 5, 14)
    base = Base(lancamentos=[
        Lancamento("1", "Despesa", "Cartão janeiro", janeiro, 10000, None, "Previsto", aba="Janeiro"),
        Lancamento("2", "Despesa", "Cartão março", marco, 20000, 5000, "Pago", aba="Março",
                   data_baixa=marco),
    ])
    assert [saldo for _, saldo in origens_historicas(base, acordo)] == [10000, 15000]
    nova = criar_acordo(base, nome="Acordo", data=acordo, selecao={"historico:1": 10000, "historico:2": 15000},
                        juros=5000, encargos=0, desconto=0, quantidade=2, primeiro=acordo)
    assert [item.data for item in nova.lancamentos[:2]] == [janeiro, marco]
    assert not list(origens_historicas(nova, acordo))
    assert nova.lancamentos[1].realizado_centavos == 5000
    assert pendencias_gerais(nova, acordo)[1] == 30000
    repo = Repositorio(tmp_path / "acordo.xlsx")
    repo.salvar(nova)
    assert repo.carregar() == nova
