"""Transições curtas para a interface Qt."""

import ctypes
import os

from PySide6.QtCore import QEasingCurve, QVariantAnimation
from PySide6.QtWidgets import QGraphicsOpacityEffect


def sistema_prefere_reducao() -> bool:
    if os.name != "nt":
        return False
    habilitado = ctypes.c_int()
    consultado = ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(habilitado), 0)
    return bool(consultado and not habilitado.value)


class Transicao:
    def __init__(self, pai):
        self.efeito = None
        self.animacao = QVariantAnimation(pai)
        self.animacao.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animacao.valueChanged.connect(self._opacidade)
        self.animacao.finished.connect(self.finalizar)

    def _opacidade(self, valor):
        if self.efeito is not None:
            self.efeito.setOpacity(valor)

    def finalizar(self):
        self.animacao.stop()
        if self.efeito is not None:
            widget = self.efeito.parent()
            self.efeito = None
            widget.setGraphicsEffect(None)

    def exibir(self, widget, *, inicio=0.78, duracao=200):
        self.finalizar()
        self.efeito = QGraphicsOpacityEffect(widget)
        self.efeito.setOpacity(inicio)
        widget.setGraphicsEffect(self.efeito)
        self.animacao.setStartValue(inicio)
        self.animacao.setEndValue(1.0)
        self.animacao.setDuration(duracao)
        self.animacao.start()
