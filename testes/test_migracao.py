from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from openpyxl import Workbook

from controle_financeiro.dados import Base, Repositorio
from controle_financeiro.migracao import ler_historico
from importar import incorporar


MESES = (
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto",
    "Setembro", "Outubro", "Novembro", "Dezembro",
)
CABECALHOS = ("PGTO", "Descrição", "Entrada prevista", "Entrada paga",
              "Saída geral prevista", "Educação", "Saída paga", "PG?")


def _historico_ficticio(caminho: Path, saida_dezembro: float = 10.25):
    livro = Workbook()
    livro.remove(livro.active)
    for ano in (2026, 2025):
        for mes, nome in reversed(tuple(enumerate(MESES, 1))):
            aba = livro.create_sheet(nome if ano == 2025 and mes % 2 else f"{nome} {ano % 100}")
            aba.append(CABECALHOS)
            aba.append((None, "Saldo inicial", 500))
            valor = saida_dezembro if (ano, mes) == (2026, 12) else 10.25
            aba.append((date(ano, mes, 5), "Despesa fictícia", None, None, valor, valor))
            if (ano, mes) == (2026, 12):
                aba.append((date(2026, 12, 6), "Nota divergente", None, None, 50, 70))
                aba.append((date(2026, 12, 7), "Parcela sem valor"))
                aba.append((date(2026, 11, 5), "Despesa fictícia", None, None, 10.25, 10.25))
            aba.append((None, None, "=SUM(C2:C3)", None, "=SUM(E2:E3)"))
    livro.save(caminho)


class MigracaoTest(unittest.TestCase):
    def setUp(self):
        temporario = TemporaryDirectory()
        self.addCleanup(temporario.cleanup)
        pasta = Path(temporario.name)
        self.fonte = pasta / "Histórico fictício.xlsx"
        self.repo = Repositorio(pasta / "Base.xlsx")
        _historico_ficticio(self.fonte)

    def test_reimportacao_preserva_origem_e_nao_recria_pendencias(self):
        bytes_fonte = self.fonte.read_bytes()
        historico = ler_historico(self.fonte)
        self.assertEqual(len(historico.lancamentos), 23)
        self.assertTrue(all(item.previsto_centavos == 1025 for item in historico.lancamentos))
        self.assertTrue(all(item.categoria == "Educação" for item in historico.lancamentos))
        self.assertEqual(len(historico.pendencias), 4)
        dezembro = {item.linha: item.motivos for item in historico.pendencias if item.mes == 12}
        self.assertIn("diverge", dezembro[4])
        self.assertIn("ausente", dezembro[5])
        self.assertIn("Data fora do mês", dezembro[6])
        self.assertIn("duplicata", dezembro[6])

        base = Base()
        self.assertEqual(sum(incorporar(base, historico).values()), 27)
        self.repo.salvar(base)
        recarregada = self.repo.carregar()
        self.assertFalse(incorporar(recarregada, ler_historico(self.fonte)))
        self.assertEqual(recarregada, base)
        self.assertEqual(self.fonte.read_bytes(), bytes_fonte)

    def test_linha_alterada_entra_em_revisao_sem_substituir_lancamento(self):
        base = ler_historico(self.fonte)
        id_dezembro = "historico-2026-12-3"
        _historico_ficticio(self.fonte, saida_dezembro=50)
        alterado = ler_historico(self.fonte)
        self.assertEqual(dict(incorporar(base, alterado)), {(2026, "em revisão"): 1})
        original = next(item for item in base.lancamentos if item.id == id_dezembro)
        revisao = next(item for item in base.pendencias if item.id.startswith(f"{id_dezembro}-"))
        self.assertEqual(original.previsto_centavos, 1025)
        self.assertIn("mudou desde a importação anterior", revisao.motivos)
        self.assertFalse(incorporar(base, alterado))
