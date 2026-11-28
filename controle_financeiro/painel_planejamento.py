"""Interface dos limites, caixa projetado e contas."""

import csv
from calendar import monthrange
from dataclasses import replace
from datetime import date
from pathlib import Path
from uuid import uuid4

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout,
    QLabel, QMessageBox, QPushButton, QTabWidget, QVBoxLayout, QWidget,
)

from .cartoes import faturas
from .categorias import CATEGORIAS
from .dados import Conta, LimiteCategoria, Transferencia
from .formularios import Formulario, valor_editavel
from .dashboard import Totais
from .painel_dashboard import Barras, _data, _moeda, _preencher, _tabela
from .planejamento import conciliar, ler_extrato, projetar, saldo_conta, uso_categoria
from .valores import centavos


class PainelPlanejamento(QTabWidget):
    def __init__(self, salvar, pai=None):
        super().__init__(pai)
        self.salvar = salvar
        self.limites = _tabela(("Categoria", "Limite", "Realizado", "Comprometido", "Disponível", "Situação"))
        self.projecao = _tabela(("Dia", "Variação", "Caixa projetado"))
        self.contas = _tabela(("Conta", "Data de abertura", "Saldo inicial", "Saldo atual"))
        self.transferencias = _tabela(("Data", "Origem", "Destino", "Valor"))
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        regra = QLabel("Orçamento por vencimento, incluindo parcelas no mês da fatura.")
        self.grafico = Barras("saldo")
        self.grafico.setMaximumHeight(180)
        self.grafico.setAccessibleName("Caixa projetado por dia")
        self._pagina("Orçamento", self.limites, (("Definir limite", self._limite),), regra)
        self._pagina("Projeção diária", self.projecao, (), self.resumo, grafico=self.grafico)
        self._pagina("Contas", self.contas, (("Nova conta", lambda: self._conta()),
                                            ("Editar conta", self._editar_conta),
                                            ("Transferir", self._transferir),
                                            ("Conciliar extrato", self._extrato)), extra=self.transferencias)

    def _pagina(self, nome, tabela, comandos, resumo=None, extra=None, grafico=None):
        pagina = QWidget()
        layout = QVBoxLayout(pagina)
        if resumo is not None:
            layout.addWidget(resumo)
        if grafico is not None:
            layout.addWidget(grafico)
        linha = QHBoxLayout()
        for rotulo, acao in comandos:
            botao = QPushButton(rotulo)
            botao.clicked.connect(acao)
            linha.addWidget(botao)
        if comandos:
            linha.addStretch()
            layout.addLayout(linha)
        layout.addWidget(tabela, 1)
        if extra is not None:
            layout.addWidget(QLabel("Transferências entre contas"))
            layout.addWidget(extra, 1)
        self.addTab(pagina, nome)

    def atualizar(self, base, ano, mes):
        self.base = base
        self.mes = date(ano, mes, 1)
        linhas = []
        for item in sorted(base.limites, key=lambda limite: limite.categoria):
            if item.mes != self.mes:
                continue
            pago, comprometido = uso_categoria(base, self.mes, item.categoria)
            disponivel = item.valor_centavos - pago - comprometido
            situacao = "Excedido" if disponivel < 0 else (
                "Perto do limite" if disponivel * 5 <= item.valor_centavos else "Dentro do limite"
            )
            linhas.append((item.categoria, *map(_moeda, (item.valor_centavos, pago, comprometido, disponivel)), situacao))
        _preencher(self.limites, linhas)
        fim = self.mes.replace(day=monthrange(ano, mes)[1])
        dias = projetar(base, self.mes, fim)
        negativo = next((dia for dia, _, saldo in dias if saldo < 0), None)
        aviso = f" · Primeiro dia negativo: {_data(negativo)}" if negativo else ""
        self.resumo.setText(f"Caixa no fim do período: {_moeda(dias[-1][2])}{aviso}" if dias
                            else "Defina o saldo inicial em Configurações para calcular a projeção.")
        _preencher(self.projecao, [(_data(dia), _moeda(movimento), _moeda(saldo))
                                  for dia, movimento, saldo in dias])
        self.grafico.grupos = [(str(dia.day), Totais(entradas_realizadas=saldo)) for dia, _, saldo in dias]
        self.grafico.redesenhar()
        _preencher(self.contas, [(item.nome, _data(item.data), _moeda(item.abertura_centavos),
                                 _moeda(saldo_conta(base, item, date.today()))) for item in base.contas])
        nomes = {item.id: item.nome for item in base.contas}
        _preencher(self.transferencias, [
            (_data(item.data), nomes.get(item.origem, item.origem), nomes.get(item.destino, item.destino),
             _moeda(item.valor_centavos)) for item in sorted(base.transferencias, key=lambda item: item.data, reverse=True)
        ])

    def _limite(self):
        form = Formulario(self, "Limite mensal por categoria")
        categorias = set(CATEGORIAS[True]) | set(CATEGORIAS[False])
        categorias.update(item.categoria for item in [*self.base.lancamentos, *self.base.compras]
                          if item.categoria and getattr(item, "tipo", "Despesa") == "Despesa")
        categoria = form.escolha("Categoria", tuple((nome, nome) for nome in sorted(categorias)))
        quantia = form.texto("Limite (R$)")
        form.aviso(f"Mês selecionado: {self.mes:%m/%Y}. Use zero para remover o limite.")

        def existente():
            return next((item for item in self.base.limites
                         if item.mes == self.mes and item.categoria == categoria.currentData()), None)

        def preencher():
            atual = existente()
            quantia.setText(valor_editavel(atual.valor_centavos) if atual else "")

        def gravar():
            valor = centavos(quantia.text())
            if valor < 0:
                raise ValueError("Informe um limite positivo ou zero.")
            anterior = existente()
            limites = [item for item in self.base.limites if item != anterior]
            if valor:
                limites.append(LimiteCategoria(uuid4().hex, self.mes, categoria.currentData(), valor))
            return self.salvar(replace(self.base, limites=limites))

        categoria.currentIndexChanged.connect(preencher)
        preencher()
        form.executar(gravar)

    def _editar_conta(self):
        linha = self.contas.currentRow()
        if linha >= 0:
            self._conta(self.base.contas[linha])

    def _conta(self, item=None):
        form = Formulario(self, "Editar conta" if item else "Nova conta")
        nome = form.texto("Nome", item.nome if item else "")
        data = form.data("Data de abertura", item.data if item else date.today())
        quantia = form.texto("Saldo inicial (R$)", valor_editavel(item.abertura_centavos if item else 0))

        def gravar():
            rotulo = nome.text().strip()
            abertura = data.date().toPython()
            if not rotulo or any(outro != item and outro.nome.casefold() == rotulo.casefold()
                                 for outro in self.base.contas):
                raise ValueError("Informe um nome de conta único.")
            if item and abertura > item.data:
                raise ValueError("A abertura só pode ser antecipada para preservar o histórico.")
            conta = Conta(item.id if item else uuid4().hex, rotulo, abertura, centavos(quantia.text()))
            contas = [conta if antigo == item else antigo for antigo in self.base.contas]
            if item is None:
                contas.append(conta)
            return self.salvar(replace(self.base, contas=contas))

        form.executar(gravar)

    def _transferir(self):
        if len(self.base.contas) < 2:
            QMessageBox.information(self, "Transferências", "Cadastre pelo menos duas contas.")
            return
        form = Formulario(self, "Transferência entre contas")
        opcoes = tuple((item.nome, item.id) for item in self.base.contas)
        origem = form.escolha("Origem", opcoes)
        destino = form.escolha("Destino", opcoes, opcoes[1][1])
        data = form.data("Data", date.today())
        valor = form.texto("Valor (R$)")

        def gravar():
            ids = origem.currentData(), destino.currentData()
            dia = data.date().toPython()
            total = centavos(valor.text())
            if ids[0] == ids[1] or total <= 0:
                raise ValueError("Escolha contas diferentes e um valor positivo.")
            if any(item.id in ids and dia < item.data for item in self.base.contas):
                raise ValueError("A transferência deve ser posterior ou igual à abertura das contas.")
            item = Transferencia(uuid4().hex, *ids, dia, total)
            return self.salvar(replace(self.base, transferencias=[*self.base.transferencias, item]))

        form.executar(gravar)

    def _extrato(self):
        form = Formulario(self, "Conta do extrato")
        if not self.base.contas:
            QMessageBox.information(self, "Conciliação", "Cadastre a conta antes de importar.")
            return
        conta_campo = form.escolha("Conta", tuple((item.nome, item.id) for item in self.base.contas))
        form.aviso("CSV com colunas data, descricao, valor e id opcional, ou arquivo OFX de conta corrente.")
        if not form.executar(lambda: True):
            return
        conta = next(item for item in self.base.contas if item.id == conta_campo.currentData())
        caminho, _ = QFileDialog.getOpenFileName(self, "Selecionar extrato", "", "Extratos (*.ofx *.csv)")
        if not caminho:
            return
        try:
            usadas = {item.id for item in self.base.conciliacoes}
            linhas = [linha for linha in ler_extrato(Path(caminho), conta.id) if linha.id not in usadas]
        except (OSError, ValueError, KeyError, csv.Error) as erro:
            QMessageBox.warning(self, "Extrato inválido", str(erro))
            return
        if not linhas:
            QMessageBox.information(self, "Conciliação", "Nenhuma linha nova para revisar.")
            return
        self._revisar_extrato(conta, linhas)

    def _revisar_extrato(self, conta, linhas):
        dialogo = QDialog(self)
        dialogo.setWindowTitle("Revisar e conciliar extrato")
        dialogo.resize(950, 500)
        layout = QVBoxLayout(dialogo)
        layout.addWidget(QLabel("Escolha o que fazer com cada linha. Nada será gravado antes de confirmar."))
        grade = _tabela(("Data", "Descrição", "Valor", "Ação"), 3)
        layout.addWidget(grade)
        _preencher(grade, [(_data(item.data), item.descricao, _moeda(item.valor), "") for item in linhas])
        nomes = {item.id: item.nome for item in self.base.cartoes}
        horizonte = max(linha.data for linha in linhas)
        abertas = faturas(self.base, horizonte=horizonte)
        referencias = {item.referencia for item in self.base.conciliacoes}
        escolhas = []
        for indice, linha in enumerate(linhas):
            campo = QComboBox()
            campo.addItem("Ignorar", None)
            campo.addItem("Criar lançamento", "novo")
            tipo = "Receita" if linha.valor > 0 else "Despesa"
            for item in self.base.lancamentos:
                dia = item.data_baixa or item.data
                if (item.tipo == tipo and not item.cancelado and item.id not in referencias
                        and item.conta_id in ("", conta.id) and abs((dia - linha.data).days) <= 10
                        and abs(linha.valor) == (item.realizado_centavos if item.realizado_centavos is not None
                                                else item.previsto_centavos)):
                    campo.addItem(f"Vincular · {item.descricao} ({_data(dia)})", item.id)
            if linha.valor < 0:
                for pagamento in self.base.pagamentos_fatura:
                    if (pagamento.id not in referencias and pagamento.data_pagamento == linha.data
                            and pagamento.total_centavos == -linha.valor):
                        nome = nomes.get(pagamento.cartao_id, "Cartão")
                        campo.addItem(f"Vincular pagamento existente · {nome} ({_data(pagamento.vencimento)})",
                                      ("pagamento", pagamento.id))
                for fatura in abertas:
                    if fatura.saldo_centavos >= -linha.valor and abs((fatura.vencimento - linha.data).days) <= 31:
                        nome = nomes.get(fatura.cartao_id, "Cartão")
                        campo.addItem(f"Baixar fatura · {nome} ({_data(fatura.vencimento)})",
                                      (fatura.cartao_id, fatura.vencimento))
            grade.setCellWidget(indice, 3, campo)
            escolhas.append(campo)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        layout.addWidget(botoes)

        def gravar():
            try:
                nova = conciliar(self.base, conta, [(linha, escolha.currentData())
                                                    for linha, escolha in zip(linhas, escolhas, strict=True)])
            except ValueError as erro:
                QMessageBox.warning(dialogo, "Conciliação", str(erro))
                return
            if self.salvar(nova):
                dialogo.accept()

        botoes.accepted.connect(gravar)
        botoes.rejected.connect(dialogo.reject)
        dialogo.exec()
