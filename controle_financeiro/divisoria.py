"""Divisória horizontal com recolhimento do painel esquerdo."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPalette
from PySide6.QtWidgets import QApplication, QSplitter, QSplitterHandle, QStyle, QStyleOption


class DivisoriaRecolhivel(QSplitter):
    def __init__(self, preferencias, chave, rotulo, largura):
        super().__init__(Qt.Orientation.Horizontal)
        self.preferencias = preferencias
        self.chave = chave
        self.rotulo = rotulo
        self.largura = largura
        self.setHandleWidth(16)
        self.splitterMoved.connect(self._guardar)

    def createHandle(self):
        return _Alca(self)

    def montar(self, painel, conteudo, largura_conteudo):
        self.addWidget(painel)
        self.addWidget(conteudo)
        self.setCollapsible(0, True)
        self.setCollapsible(1, False)
        self.setStretchFactor(0, 0)
        self.setStretchFactor(1, 1)
        aberto = self.preferencias.value(self.chave, True, bool)
        self.setSizes([self.largura if aberto else 0, largura_conteudo])
        self.handle(1).atualizar()

    def alternar(self):
        painel, conteudo = self.sizes()
        total = painel + conteudo
        if painel:
            self.largura = painel
            self.setSizes([0, total])
        else:
            self.setSizes([self.largura, max(1, total - self.largura)])
        self._guardar()

    def _guardar(self, *_):
        painel = self.sizes()[0]
        if painel:
            self.largura = painel
        self.preferencias.setValue(self.chave, bool(painel))
        self.handle(1).atualizar()


class _Alca(QSplitterHandle):
    def __init__(self, divisoria):
        super().__init__(Qt.Orientation.Horizontal, divisoria)
        self._inicio = None
        self._arrastou = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def atualizar(self):
        divisoria = self.splitter()
        verbo = "Recolher" if divisoria.sizes()[0] else "Expandir"
        self.setAccessibleName(f"{verbo} {divisoria.rotulo}")
        self.setToolTip(f"{self.accessibleName()} · arraste para ajustar")
        self.update()

    def mousePressEvent(self, evento):
        if evento.button() == Qt.MouseButton.LeftButton:
            self._inicio = evento.globalPosition()
            self._arrastou = False
        super().mousePressEvent(evento)

    def mouseMoveEvent(self, evento):
        if self._inicio is not None and not self._arrastou:
            if (evento.globalPosition() - self._inicio).manhattanLength() < QApplication.startDragDistance():
                return
            self._arrastou = True
        super().mouseMoveEvent(evento)

    def mouseReleaseEvent(self, evento):
        clique = self._inicio is not None and not self._arrastou and evento.button() == Qt.MouseButton.LeftButton
        self._inicio = None
        super().mouseReleaseEvent(evento)
        if clique:
            self.splitter().alternar()

    def keyPressEvent(self, evento):
        if evento.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.splitter().alternar()
            evento.accept()
        else:
            super().keyPressEvent(evento)

    def paintEvent(self, evento):
        pintor = QPainter(self)
        cor = self.palette().color(QPalette.ColorRole.Highlight if self.hasFocus() else QPalette.ColorRole.Mid)
        pintor.setPen(cor)
        centro = self.rect().center()
        pintor.drawLine(centro.x(), 3, centro.x(), max(3, centro.y() - 11))
        pintor.drawLine(centro.x(), centro.y() + 11, centro.x(), self.height() - 4)
        opcao = QStyleOption()
        opcao.initFrom(self)
        opcao.rect = self.rect().adjusted(2, centro.y() - 7, -2, -(self.height() - centro.y() - 8))
        seta = (QStyle.PrimitiveElement.PE_IndicatorArrowLeft if self.splitter().sizes()[0]
                else QStyle.PrimitiveElement.PE_IndicatorArrowRight)
        self.style().drawPrimitive(seta, opcao, pintor, self)
