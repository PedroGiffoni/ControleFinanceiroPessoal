import unittest
from os import environ
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from unittest.mock import patch

from controle_financeiro.dados import Repositorio
from controle_financeiro.web import criar_app


class WebTest(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.caminho = Path(pasta.name) / "operacional.xlsx"
        self.chave = uuid4().hex
        self.client = criar_app(self.caminho, self.chave).test_client()

    def login(self, senha=None):
        return self.client.post("/api/login", json={"usuario": "admin", "senha": senha or self.chave})

    def post(self, operacao, dados, envio=None):
        return self.client.post(f"/api/{operacao}", json={
            **dados, "envio": envio or str(uuid4()),
        })

    def consultar(self):
        resposta = self.client.get("/api/mes?mes=2026-12")
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("no-store", resposta.headers["Cache-Control"])
        return resposta.json

    def test_senha_de_teste_expira_com_a_sessao(self):
        with patch.dict(environ, {"CONTA_CERTA_SENHA_TESTE": "123456", "CONTA_CERTA_TESTE_ATE": "1060"}):
            self.client = criar_app(self.caminho, self.chave).test_client()
        with patch("controle_financeiro.web.time", return_value=1000), patch(
            "controle_financeiro.web.monotonic", return_value=500,
        ):
            resposta = self.login("123456")
            self.assertEqual(resposta.status_code, 200)
            self.assertIn("Max-Age=60", resposta.headers["Set-Cookie"])
        with patch("controle_financeiro.web.time", return_value=1060), patch(
            "controle_financeiro.web.monotonic", return_value=560,
        ):
            self.assertEqual(self.client.get("/api/mes").status_code, 401)
            self.assertEqual(self.login("123456").status_code, 401)
            self.assertEqual(self.login().status_code, 200)

    def test_acesso_e_lancamento_com_baixa(self):
        for path in ("/", "/login", "/conta"):
            with self.client.get(path) as resposta:
                self.assertIn(b"Conta Certa", resposta.data)
        for path in ("/api/mes", "/api/backup"):
            self.assertEqual(self.client.get(path).status_code, 401)
        self.assertEqual(self.post("lancamentos", {}).status_code, 401)
        self.assertEqual(self.client.get("/healthz").status_code, 200)
        self.assertFalse(self.caminho.exists())
        self.assertEqual(self.login("senha incorreta").status_code, 401)
        resposta_login = self.client.post("/api/login", base_url="https://localhost", json={
            "usuario": "admin", "senha": self.chave,
        })
        self.assertEqual(resposta_login.status_code, 200)
        self.assertNotIn(self.chave, resposta_login.get_data(as_text=True))
        cookie = self.client.get_cookie("conta_certa_sessao")
        self.assertTrue(cookie.http_only)
        self.assertTrue(cookie.secure)
        self.assertEqual(cookie.same_site, "Strict")
        self.assertEqual(self.post("abertura", {"data de referência": "2026-12-01", "valor": -1000}).status_code, 201)
        self.assertEqual(self.consultar()["abertura"]["valor"], -1000)
        self.assertEqual(self.post("lancamentos", {
            "tipo": "Receita", "descrição": "Receita fictícia", "vencimento": "2026-12-05", "valor": 25_000,
        }).status_code, 201)
        lancamento, = self.consultar()["lancamentos"]
        self.assertEqual(self.post("baixas", {
            "lançamento": lancamento["id"], "data efetiva": "2026-12-06", "valor": 25_000,
        }).status_code, 201)
        atualizado, = self.consultar()["lancamentos"]
        self.assertEqual(atualizado["realizado"], 25_000)
        self.assertFalse(atualizado["pode_baixar"])
        self.assertEqual(self.client.post("/api/logout", json={}).status_code, 200)
        self.client.set_cookie("conta_certa_sessao", cookie.value)
        self.assertEqual(self.client.get("/api/mes").status_code, 401)
        self.assertEqual(self.client.get("/api/backup").status_code, 401)

    def test_pagamento_parcial_idempotente_e_backup(self):
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.post("cartoes", {
            "nome": "Meu cartão", "fechamento": 10, "vencimento": 20,
        }).status_code, 201)
        cartao, = self.consultar()["cartoes"]
        for descricao in ("Monitor", "Outra compra"):
            self.assertEqual(self.post("compras", {
                "cartão": cartao["id"], "descrição": descricao, "data da compra": "2026-12-02",
                "parcelas": 2, "valor": 20_000,
            }).status_code, 201)
        fatura, = self.consultar()["faturas"]
        monitor, outra = fatura["parcelas"]
        pagamento = {
            "cartão": cartao["id"], "vencimento": fatura["vencimento"], "parcela": monitor["id"],
            "data efetiva": "2026-12-07", "valor": 4_000,
        }
        self.assertEqual(self.post("pagamentos", {**pagamento, "valor": 10_001}).status_code, 400)
        envio = str(uuid4())
        self.assertEqual(self.post("pagamentos", pagamento, envio).status_code, 201)
        self.client = criar_app(self.caminho, self.chave).test_client()
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.post("pagamentos", pagamento, envio).status_code, 200)
        fatura, = self.consultar()["faturas"]
        self.assertEqual(fatura["saldo"], 16_000)
        self.assertEqual([(p["id"], p["saldo"]) for p in fatura["parcelas"]], [
            (monitor["id"], 6_000), (outra["id"], 10_000),
        ])
        self.assertEqual(len(fatura["pagamentos"]), 1)
        with self.client.get("/api/backup") as resposta:
            self.assertEqual(resposta.status_code, 200)
            backup = self.caminho.with_name("backup.xlsx")
            backup.write_bytes(resposta.data)
        self.assertEqual(Repositorio(backup).carregar(), Repositorio(self.caminho).carregar())
