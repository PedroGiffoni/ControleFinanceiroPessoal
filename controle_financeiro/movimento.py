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
        self.efeitos = []
        self.curva = QEasingCurve(QEasingCurve.Type.OutCubic)
        self.animacao = QVariantAnimation(pai)
        self.animacao.valueChanged.connect(self._opacidade)
        self.animacao.finished.connect(self.finalizar)

    def _opacidade(self, instante):
        for efeito, inicio, atraso, duracao in self.efeitos:
            progresso = min(1.0, max(0.0, (instante - atraso) / duracao))
            efeito.setOpacity(inicio + (1 - inicio) * self.curva.valueForProgress(progresso))

    def finalizar(self):
        self.animacao.stop()
        efeitos, self.efeitos = self.efeitos, []
        for efeito, *_ in efeitos:
            widget = efeito.parent()
            widget.setGraphicsEffect(None)

    def exibir(self, widget, *, inicio=0.72, duracao=230):
        self.exibir_em_sequencia((widget,), inicio=inicio, duracao=duracao)

    def exibir_em_sequencia(self, widgets, *, inicio=0.74, duracao=230, intervalo=45):
        self.finalizar()
        for widget in widgets:
            if not widget.isVisible() or widget.graphicsEffect() is not None:
                continue
            efeito = QGraphicsOpacityEffect(widget)
            efeito.setOpacity(inicio)
            widget.setGraphicsEffect(efeito)
            self.efeitos.append((efeito, inicio, len(self.efeitos) * intervalo, duracao))
        if not self.efeitos:
            return
        total = self.efeitos[-1][2] + duracao
        self.animacao.setStartValue(0.0)
        self.animacao.setEndValue(float(total))
        self.animacao.setDuration(total)
        self.animacao.start()
