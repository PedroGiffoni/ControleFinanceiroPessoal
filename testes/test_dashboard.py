from datetime import date
from unittest import TestCase

from controle_financeiro.cartoes import Cartao, CompraCartao, PagamentoFatura, ParcelaCartao
from controle_financeiro.dados import Base, Lancamento
from controle_financeiro.dashboard import (
    Filtro, Totais, calcular_totais, composicao, consultar, evolucao, intervalo_anual, juros, periodo,
)
from controle_financeiro.fluxo import Recorrencia, juros_do_periodo


class DashboardTest(TestCase):
    def setUp(self):
        vencimento = date(2025, 12, 10)
        self.base = Base(
            lancamentos=[
                Lancamento("r", "Receita", "Receita", date(2025, 12, 5), 900, 920, "Recebido"),
                Lancamento("d", "Despesa", "Manutenção", vencimento, 200, 230, "Pago", categoria="Casa",
                           essencial=True, tags="Contas da casa", juros_centavos=30, data_baixa=date(2026, 1, 2)),
                Lancamento("x", "Despesa", "Cancelado", vencimento, 300, None, "Cancelado", cancelado=True),
            ],
            recorrencias=[Recorrencia("s", "Despesa", "Assinatura", vencimento, 10, 81, categoria="Assinaturas")],
            cartoes=[Cartao("c", "Cartão de teste", 2, 10)],
            compras=[CompraCartao("cc", "c", "Compra", date(2025, 12, 2), 101, 1, categoria="Casa", essencial=True)],
            parcelas=[ParcelaCartao("pc", "cc", 1, 101, vencimento)],
            pagamentos_fatura=[PagamentoFatura("p", "c", vencimento, date(2026, 1, 1), 51, juros_centavos=21)],
        )

    def test_evolucao_e_composicao_fecham_com_os_lancamentos_filtrados(self):
        inicio, fim = periodo(2025, 12, "mensal")
        detalhes = consultar(self.base, inicio, fim, Filtro())
        esperado = Totais(900, 920, 382, 281)
        self.assertEqual(calcular_totais(detalhes), esperado)
        grupos = evolucao(detalhes, inicio, fim, "mensal")
        self.assertEqual(tuple(sum(serie) for serie in zip(*(total.series() for _, total in grupos))), esperado.series())
        self.assertEqual(composicao(detalhes, "Despesa", False), [("Casa", 301), ("Assinaturas", 81)])

        somente_cartao = consultar(self.base, inicio, fim, Filtro(cartao="Cartão de teste", essencialidade="essencial"))
        self.assertEqual([lancamento.id for lancamento in somente_cartao], ["pc"])
        self.assertEqual(calcular_totais(somente_cartao).saidas_realizadas, 51)
        somente_casa = consultar(self.base, inicio, fim, Filtro(grupo="casa"))
        self.assertEqual([lancamento.id for lancamento in somente_casa], ["d", "pc"])

    def test_compara_o_mesmo_intervalo_e_o_ano_completo(self):
        inicio = fim = date(2024, 2, 29)
        self.assertEqual(intervalo_anual(inicio, fim, 2025, False), (date(2025, 2, 28), date(2025, 2, 28)))
        self.assertEqual(intervalo_anual(inicio, fim, 2025, True), (date(2025, 1, 1), date(2025, 12, 31)))

    def test_juros_sao_reconciliados_na_data_da_baixa(self):
        inicio, fim = periodo(2025, 12, "mensal")
        self.assertEqual(juros(self.base, inicio, fim), [])
        janeiro_inicio, janeiro_fim = periodo(2026, 1, "mensal")
        eventos = juros(self.base, janeiro_inicio, janeiro_fim)
        self.assertEqual([evento.centavos for evento in eventos], [21, 30])
        self.assertEqual(sum(evento.centavos for evento in eventos), juros_do_periodo(self.base, janeiro_inicio, janeiro_fim))
