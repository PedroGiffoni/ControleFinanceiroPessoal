"""Campos para operações do fluxo de caixa e da revisão do histórico."""

from datetime import date
from decimal import Decimal

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QSpinBox,
)

from .categorias import CATEGORIAS


def seletor_categoria(essencial, *, tipo=None, atual="", classe_original=None):
    campo = QComboBox()
    campo.setAccessibleName("Categoria")
    anterior = None
    escolhas = {}

    def atualizar():
        nonlocal anterior
        if anterior is not None:
            escolhas[anterior] = campo.currentText() if campo.isEditable() else campo.currentData()
        receita = tipo is not None and tipo.currentData() == "Receita"
        classe = essencial.currentData()
        anterior = ("receita",) if receita else ("despesa", classe)
        inicial = atual if receita or classe is classe_original else ""
        selecionada = escolhas.get(anterior, inicial)
        campo.clear()
        campo.setEditable(receita)
        if receita:
            campo.setEnabled(True)
            campo.setEditText(selecionada or "")
            return
        campo.addItem("Selecione a categoria", "")
        for nome in CATEGORIAS.get(classe, ()):
            campo.addItem(nome, nome)
        if inicial and campo.findData(inicial) < 0:
            campo.addItem(inicial, inicial)
        campo.setCurrentIndex(max(0, campo.findData(selecionada)))
        campo.setEnabled(classe is not None or bool(inicial))

    def valor():
        return campo.currentText().strip() if campo.isEditable() else campo.currentData() or ""

    essencial.currentIndexChanged.connect(atualizar)
    if tipo is not None:
        essencial.setEnabled(tipo.currentData() == "Despesa")
        tipo.currentIndexChanged.connect(lambda: essencial.setEnabled(tipo.currentData() == "Despesa"))
        tipo.currentIndexChanged.connect(atualizar)
    atualizar()
    return campo, valor


def valor_editavel(valor: int | None) -> str:
    if valor is None:
        return ""
    return format(Decimal(valor) / 100, ".2f").replace(".", ",")


def _campo_data(valor: date) -> QDateEdit:
    campo = QDateEdit(QDate(valor.year, valor.month, valor.day))
    campo.setDisplayFormat("dd/MM/yyyy")
    campo.setCalendarPopup(True)
    return campo


class Formulario(QDialog):
    def __init__(self, pai, titulo: str):
        super().__init__(pai)
        self.setWindowTitle(titulo)
        self.setMinimumWidth(415)
        self.layout = QFormLayout(self)

    def texto(self, rotulo: str, valor: str = "") -> QLineEdit:
        campo = QLineEdit(valor)
        campo.setMaxLength(300)
        self.layout.addRow(rotulo, campo)
        return campo

    def data(self, rotulo: str, valor: date) -> QDateEdit:
        campo = _campo_data(valor)
        self.layout.addRow(rotulo, campo)
        return campo

    def numero(self, rotulo: str, valor: int, minimo: int, maximo: int) -> QSpinBox:
        campo = QSpinBox()
        campo.setRange(minimo, maximo)
        campo.setValue(valor)
        self.layout.addRow(rotulo, campo)
        return campo

    def data_opcional(self, rotulo: str, valor: date | None, sugerida: date):
        campo = _campo_data(valor or sugerida)
        opcao = QCheckBox("Informar")
        opcao.setChecked(valor is not None)
        campo.setEnabled(opcao.isChecked())
        opcao.toggled.connect(campo.setEnabled)
        linha = QHBoxLayout()
        linha.addWidget(opcao)
        linha.addWidget(campo, 1)
        self.layout.addRow(rotulo, linha)
        return opcao, campo

    def escolha(self, rotulo: str, opcoes: tuple, atual=None) -> QComboBox:
        campo = QComboBox()
        for texto, dado in opcoes:
            campo.addItem(texto, dado)
        indice = campo.findData(atual)
        if indice >= 0:
            campo.setCurrentIndex(indice)
        self.layout.addRow(rotulo, campo)
        return campo

    def aviso(self, texto: str):
        rotulo = QLabel(texto)
        rotulo.setWordWrap(True)
        self.layout.addRow(rotulo)

    def executar(self, acao) -> bool:
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Save).setText("Salvar")
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")

        def confirmar():
            try:
                if acao():
                    self.accept()
            except ValueError as erro:
                QMessageBox.warning(self, "Confira os dados", str(erro))

        botoes.accepted.connect(confirmar)
        botoes.rejected.connect(self.reject)
        self.layout.addRow(botoes)
        return bool(self.exec())
