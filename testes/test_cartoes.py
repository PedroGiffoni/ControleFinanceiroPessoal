import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from controle_financeiro.cartoes import (
    baixas_cartao,
    editar_compra,
    faturas,
    lancamentos_cartao,
    mover_parcela,
    ratear_principal,
    registrar_compra,
    registrar_pagamento,
    salvar_cartao,
)
from controle_financeiro.dados import Base, Repositorio


class CartoesTest(unittest.TestCase):
    def setUp(self):
        self.base = salvar_cartao(Base(), "Cartão fictício", 10, 20)
        self.cartao_id = self.base.cartoes[0].id
        self.compra_em = date(2026, 12, 10)
        self.vence_em = date(2026, 12, 20)

    def _comprar(self, base, descricao, valor, parcelas=1, data_compra=None):
        return registrar_compra(
            base, cartao_id=self.cartao_id, descricao=descricao, valor_centavos=valor,
            quantidade_parcelas=parcelas, data_compra=data_compra or self.compra_em,
        )

    def _pagar(self, base, principal, efetivado, **ajustes):
        return registrar_pagamento(
            base, cartao_id=self.cartao_id, vencimento=self.vence_em,
            data_pagamento=efetivado, principal_centavos=principal, **ajustes,
        )

    def test_fechamento_inclusivo_parcelas_e_centavos_no_ano_seguinte(self):
        base = self._comprar(self.base, "Compra teste", 60_001, 3)
        self.assertEqual([(item.valor_centavos, item.vencimento) for item in base.parcelas], [
            (20_001, date(2026, 12, 20)), (20_000, date(2027, 1, 20)), (20_000, date(2027, 2, 20)),
        ])
        depois_do_fechamento = self._comprar(base, "Outra compra", 1_999, data_compra=date(2026, 12, 11))
        self.assertEqual(depois_do_fechamento.parcelas[-1].vencimento, date(2027, 1, 20))
        self.assertEqual(base.compras[0].valor_centavos, sum(p.valor_centavos for p in base.parcelas))
        self.assertEqual(len(self.base.compras), 0)

    def test_calendario_nominal_e_edicao_preservam_vencimentos_ja_atribuidos(self):
        anterior = self._comprar(self.base, "Compra anterior", 1000)
        trocado = salvar_cartao(anterior, "Mesmo cartão", 20, 31, id=self.cartao_id)
        nova = self._comprar(trocado, "Novo ciclo", 2000, 2, date(2027, 2, 20))
        self.assertEqual(nova.parcelas[0].vencimento, date(2026, 12, 20))
        self.assertEqual([p.vencimento for p in nova.parcelas[1:]], [date(2027, 2, 28), date(2027, 3, 31)])

    def test_pagamento_parcial_quitacao_com_juros_e_data_efetiva_distinta(self):
        base = self._comprar(self.base, "Supermercado", 100_000)
        base = self._comprar(base, "Restante da fatura", 200_000)
        base = self._comprar(base, "Outra fatura", 50_000, data_compra=date(2026, 12, 11))
        parcial = self._pagar(base, 150_000, date(2026, 12, 19))
        self.assertEqual(faturas(parcial)[0].saldo_centavos, 150_000)
        self.assertEqual([item.realizado_centavos for item in lancamentos_cartao(parcial)], [50_000, 100_000, None])
        self.assertEqual(lancamentos_cartao(parcial)[0].status, "Em fatura parcialmente paga")

        quitada = self._pagar(parcial, 150_000, date(2027, 1, 3), juros_centavos=3_000, motivo="Juros por atraso")
        self.assertEqual(faturas(quitada)[0].saldo_centavos, 0)
        derivadas = lancamentos_cartao(quitada)
        self.assertEqual([item.status for item in derivadas], ["Pago", "Pago", "A pagar"])
        self.assertTrue(all(item.forma == "Cartão" and item.data_baixa is None for item in derivadas))
        self.assertEqual(derivadas[0].data, self.vence_em)
        self.assertEqual(lancamentos_cartao(quitada, ate=date(2026, 12, 31)), lancamentos_cartao(parcial))
        self.assertEqual(baixas_cartao(quitada), [(date(2026, 12, 19), 150_000, 0), (date(2027, 1, 3), 153_000, 3_000)])
        with TemporaryDirectory() as pasta:
            repo = Repositorio(Path(pasta) / "teste.xlsx")
            repo.salvar(quitada)
            self.assertEqual(repo.carregar(), quitada)

    def test_rateio_deterministico_fecha_centavos_e_ajuste_exige_motivo(self):
        base = self._comprar(self.base, "Primeira compra", 99)
        base = self._comprar(base, "Segunda compra", 99)
        base = self._comprar(base, "Terceira compra", 99)
        with self.assertRaisesRegex(ValueError, "motivo"):
            self._pagar(base, 100, self.vence_em, juros_centavos=1)
        parcial = self._pagar(base, 100, self.vence_em)
        rateio = ratear_principal(faturas(parcial)[0])
        self.assertEqual(sorted(rateio.values()), [33, 33, 34])
        self.assertEqual(rateio, ratear_principal(faturas(parcial)[0]))

    def test_pagamento_direcionado_preserva_rateio_anterior_e_saldo_da_parcela(self):
        base = self._comprar(self.base, "Compra parcelada", 20_000, 2)
        base = self._comprar(base, "Outra compra", 20_000)
        primeira, futura, outra = base.parcelas
        parcial = self._pagar(base, 6_000, self.vence_em)
        parcial = self._pagar(parcial, 3_000, self.vence_em, parcela_id=primeira.id)
        fatura = faturas(parcial)[0]
        self.assertEqual(ratear_principal(fatura), {primeira.id: 5_000, outra.id: 4_000})
        self.assertEqual(fatura.saldo_parcela(primeira), 5_000)
        self.assertEqual(fatura.saldo_centavos, 21_000)
        with self.assertRaisesRegex(ValueError, "saldo da parcela"):
            self._pagar(parcial, 5_001, self.vence_em, parcela_id=primeira.id)
        with self.assertRaisesRegex(ValueError, "Parcela da fatura"):
            self._pagar(parcial, 1, self.vence_em, parcela_id=futura.id)
        with self.assertRaisesRegex(ValueError, "parcela específica"):
            mover_parcela(parcial, primeira.id, futura.vencimento, manter_credito=True)
        quitada = self._pagar(parcial, 21_000, self.vence_em)
        self.assertEqual(ratear_principal(faturas(quitada)[0]), {primeira.id: 10_000, outra.id: 20_000})
        with TemporaryDirectory() as pasta:
            repo = Repositorio(Path(pasta) / "teste.xlsx")
            repo.salvar(parcial)
            self.assertEqual(repo.carregar(), parcial)

    def test_movimentacao_solo_e_seguinte_preserva_origem_e_bloqueia_excedente(self):
        base = self._comprar(self.base, "Compra", 60_000, 3)
        id_primeira = base.parcelas[0].id
        solo = mover_parcela(base, id_primeira, date(2027, 1, 20))
        self.assertEqual([p.vencimento for p in solo.parcelas], [
            date(2027, 1, 20), date(2027, 1, 20), date(2027, 2, 20),
        ])
        seguintes = mover_parcela(base, id_primeira, date(2027, 1, 20), seguintes=True)
        self.assertEqual([p.vencimento for p in seguintes.parcelas], [
            date(2027, 1, 20), date(2027, 2, 20), date(2027, 3, 20),
        ])
        parcial = self._pagar(base, 2000, self.vence_em)
        with self.assertRaisesRegex(ValueError, "pagos a mais"):
            mover_parcela(parcial, id_primeira, date(2027, 1, 20))
        self.assertEqual(faturas(parcial)[0].saldo_centavos, 18_000)
        self.assertEqual(parcial.parcelas[0].vencimento, self.vence_em)
        com_credito = mover_parcela(parcial, id_primeira, date(2027, 1, 20), manter_credito=True)
        original = faturas(com_credito)[0]
        self.assertEqual(original.credito_centavos, 2000)
        self.assertEqual(original.saldo_centavos, 0)
        self.assertEqual(ratear_principal(original), {})
        self.assertEqual(com_credito.pagamentos_fatura, parcial.pagamentos_fatura)

    def test_agendamento_de_ciclo_preserva_parcelas_e_aplica_por_data_da_compra(self):
        base = self._comprar(self.base, "Compra anterior", 1000)
        cartao = base.cartoes[0]
        editada = salvar_cartao(base, cartao.nome, 18, 25, id=cartao.id, inicio=date(2027, 1, 1))
        self.assertEqual(editada.parcelas, base.parcelas)
        for dia, vence in [(date(2026, 12, 18), date(2027, 1, 20)),
                           (date(2027, 1, 18), date(2027, 1, 25)),
                           (date(2027, 1, 19), date(2027, 2, 25))]:
            nova = registrar_compra(editada, cartao_id=cartao.id, descricao="Compra", data_compra=dia,
                                    valor_centavos=100, quantidade_parcelas=1)
            self.assertEqual(nova.parcelas[-1].vencimento, vence)

    def test_edicao_da_data_pode_preservar_ou_recalcular_o_vencimento(self):
        base = self._comprar(self.base, "Compra", 1000)
        id_compra = base.compras[0].id
        campos = {
            "descricao": "Compra revisada", "data_compra": date(2026, 12, 11),
            "valor_centavos": 1500, "quantidade_parcelas": 1,
            "categoria": "Supermercado", "essencial": True, "tags": "Contas de casa",
        }
        mantida = editar_compra(base, id_compra, **campos)
        recalculada = editar_compra(base, id_compra, recalcular=True, **campos)
        self.assertEqual(mantida.parcelas[0].vencimento, self.vence_em)
        self.assertEqual(recalculada.parcelas[0].vencimento, date(2027, 1, 20))
        self.assertEqual(recalculada.parcelas[0].id, base.parcelas[0].id)
        self.assertEqual(recalculada.parcelas[0].valor_centavos, 1500)
        self.assertTrue(lancamentos_cartao(recalculada)[0].essencial)
