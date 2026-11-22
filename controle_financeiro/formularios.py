"""Campos para operações do fluxo de caixa e da revisão do histórico."""

import re
from datetime import date
from decimal import Decimal

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QSpinBox,
)


def centavos(texto: str) -> int:
    texto = texto.removeprefix("R$").strip().replace("−", "-")
    if re.fullmatch(r"-?(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d{1,2})?", texto):
        texto = texto.replace(".", "").replace(",", ".")
    elif not re.fullmatch(r"-?\d+\.\d{1,2}", texto):
        raise ValueError("Informe um valor com até duas casas decimais, como 123,45.")
    return int(Decimal(texto) * 100)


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
