import json
import unittest
from datetime import date

from controle_financeiro.dados import Pendencia
from controle_financeiro.revisao import filtrar_pendencias, sugerir_revisao


def pendencia(id="linha", ano=2026, mes=12, data=date(2026, 12, 20), descricao="Energia",
              motivos="Possível duplicata.", decisao="", **originais):
    colunas = {
        f"C{indice}": {"cabecalho": campo, "valor": valor}
        for indice, (campo, valor) in enumerate(originais.items())
    }
    return Pendencia(id, "Aba histórica", 20, ano, mes, data, descricao, motivos, "fictício", json.dumps(colunas), decisao)


class RevisaoTest(unittest.TestCase):
    def test_periodo_situacao_e_busca_sem_acentos(self):
        linhas = [
            pendencia("mais_recente", descricao="Tarifa bancária"),
            pendencia("antiga", 2025, 3, motivos="Data fora do mês da aba.", descricao="Energia"),
            pendencia("decidida", 2025, 11, motivos="Possível duplicata.", decisao="Importada"),
        ]
        self.assertEqual([item.id for item in filtrar_pendencias(linhas)], ["antiga", "decidida", "mais_recente"])
        self.assertEqual([item.id for item in filtrar_pendencias(linhas, ano=2025, decisao="")], ["antiga"])
        self.assertEqual([item.id for item in filtrar_pendencias(linhas, ano=2025, mes=11)], ["decidida"])
        self.assertEqual([item.id for item in filtrar_pendencias(linhas, busca="mes ENERGIA")], ["antiga"])
        self.assertEqual([item.id for item in filtrar_pendencias(linhas, busca="bancaria")], ["mais_recente"])

    def test_realizado_sem_marcacao_pede_confirmacao(self):
        item = pendencia(
            motivos="Valor realizado sem marcação de baixa.",
            **{"Saída geral prevista": 90.13, "Saída paga": 88.97},
        )
        sugestao = sugerir_revisao(item)
        self.assertEqual((sugestao.tipo, sugestao.previsto, sugestao.realizado), ("Despesa", 9013, 8897))
        self.assertTrue(sugestao.confirmar_realizado)
        self.assertEqual(sugestao.vencimento, date(2026, 12, 20))

    def test_marcacao_ok_sem_valor_realizado_nunca_copia_a_previsao(self):
        item = pendencia(
            motivos="Marcado como pago ou recebido sem valor realizado.",
            **{"Entrada prevista": 150, "Pg?": "OK"},
        )
        sugestao = sugerir_revisao(item)
        self.assertEqual(sugestao.tipo, "Receita")
        self.assertEqual(sugestao.previsto, 15000)
        self.assertIsNone(sugestao.realizado)

    def test_data_ausente_ou_de_outro_mes_nunca_e_sugerida(self):
        for valor, motivo in ((None, "Data ausente ou inválida."), (date(2026, 11, 22), "Data fora do mês da aba.")):
            with self.subTest(data=valor):
                item = pendencia(data=valor, motivos=motivo, **{"Saída geral prevista": 55.50})
                sugestao = sugerir_revisao(item)
                self.assertIsNone(sugestao.vencimento)
                self.assertEqual(sugestao.previsto, 5550)

    def test_tipo_misto_e_divergencia_de_categoria_nao_preenchem_valores(self):
        misto = sugerir_revisao(pendencia(**{"Entrada prevista": 100, "Saída paga": 40}))
        self.assertEqual((misto.tipo, misto.previsto, misto.realizado), (None, None, None))
        divergente = sugerir_revisao(pendencia(
            motivos="Valor da saída diverge do valor registrado nas categorias.",
            **{"Saída geral prevista": 111, "Dívidas": 188.77},
        ))
        self.assertEqual((divergente.tipo, divergente.previsto, divergente.realizado), ("Despesa", None, None))

    def test_duplicacao_de_coluna_e_formula_sem_cache_nao_geram_sugestao(self):
        dados = {
            "C": {"cabecalho": "Entrada prevista", "valor": "=A4+B4", "valor_em_cache": None},
            "D": {"cabecalho": "Entrada paga", "valor": 42},
            "E": {"cabecalho": "Entrada paga", "valor": 84},
        }
        item = Pendencia("formula", "Aba", 20, 2026, 12, None, "", "", "fictício", json.dumps(dados))
        sugestao = sugerir_revisao(item)
        self.assertEqual((sugestao.tipo, sugestao.previsto, sugestao.realizado), (None, None, None))
