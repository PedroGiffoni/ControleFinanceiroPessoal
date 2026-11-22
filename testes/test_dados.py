import os
import unittest
import json
from dataclasses import astuple, fields, replace
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import BadZipFile

from openpyxl import Workbook

from controle_financeiro.dados import Base, Lancamento, Pendencia, Repositorio


class PersistenciaTest(unittest.TestCase):
    def setUp(self):
        diretorio = TemporaryDirectory()
        self.addCleanup(diretorio.cleanup)
        self.pasta = Path(diretorio.name)
        self.repo = Repositorio(self.pasta / "base.xlsx")
        receita = Lancamento("r1", "Receita", "Receita fictícia", date(2026, 11, 5), 12345, None, "Previsto")
        despesa = Lancamento("d1", "Despesa", "=texto da fonte", date(2026, 11, 9), 2345, None, "Previsto")
        revisao = Pendencia("p1", "Novembro", 11, 2026, 11, None, "", "Sem data", "teste", '{}')
        self.base_a = Base([receita, despesa], [revisao])
        self.base_b = Base([receita, replace(despesa, previsto_centavos=2445)], [revisao])

    def test_interrupcao_preserva_ultima_gravacao(self):
        self.repo.salvar(self.base_a)
        with patch("controle_financeiro.dados.os.replace", side_effect=PermissionError("Arquivo em uso")):
            with self.assertRaises(PermissionError):
                self.repo.salvar(self.base_b)
        self.assertEqual(self.repo.carregar(), self.base_a)
        self.assertEqual(sorted(self.pasta.glob("*.xlsx")), [self.repo.caminho])

    def test_restauracao_valida_recupera_dados_e_invalida_preserva_base(self):
        self.repo.salvar(self.base_a)
        backup = self.pasta / "backup.xlsx"
        self.repo.criar_backup(backup)
        self.repo.salvar(self.base_b)
        invalido = self.pasta / "invalido.xlsx"
        invalido.write_bytes(b"conteudo invalido")
        with self.assertRaises(BadZipFile):
            self.repo.restaurar(invalido)
        self.assertEqual(self.repo.carregar(), self.base_b)
        self.repo.restaurar(backup)
        self.assertEqual(self.repo.carregar(), self.base_a)

    @unittest.skipUnless(os.name == "nt", "Bloqueio de compartilhamento específico do Windows")
    def test_arquivo_em_uso_preserva_xlsx(self):
        self.repo.salvar(self.base_a)
        with self.repo.caminho.open("rb"), self.assertRaises(PermissionError):
            self.repo.salvar(self.base_b)
        self.assertEqual(self.repo.carregar(), self.base_a)

    def test_apenas_um_escritor_por_base(self):
        with self.repo.bloqueio():
            with self.assertRaisesRegex(OSError, "outro processo"), self.repo.bloqueio():
                self.fail("A segunda instância obteve o bloqueio")
        with self.repo.bloqueio():
            self.assertEqual(self.repo.carregar(), Base())

    def test_base_da_primeira_etapa_pode_ser_salva_na_nova_versao(self):
        dados = json.dumps({"G": {"cabecalho": "ASSINATURAS", "valor": 23.45}})
        antigo = replace(self.base_a.lancamentos[1], aba="Novembro 26", linha=10, dados_originais=dados)
        livro = Workbook()
        livro.active.title = "Metadados"
        livro.active.append(("versão", 1))
        lancamentos = livro.create_sheet("Lançamentos")
        lancamentos.append(tuple(campo.name for campo in fields(Lancamento)[:11]))
        lancamentos.append(astuple(antigo)[:11])
        lancamentos["C2"].data_type = "s"
        revisao = livro.create_sheet("Revisão")
        revisao.append(tuple(campo.name for campo in fields(Pendencia)[:10]))
        revisao.append(astuple(self.base_a.pendencias[0])[:10])
        livro.save(self.repo.caminho)

        base = self.repo.carregar()
        self.assertEqual(base.lancamentos, [replace(antigo, categoria="Assinaturas")])
        self.assertIsNone(base.abertura)
        self.assertEqual(base.pendencias, self.base_a.pendencias)
        self.repo.salvar(base)
        self.assertEqual(self.repo.carregar(), base)
