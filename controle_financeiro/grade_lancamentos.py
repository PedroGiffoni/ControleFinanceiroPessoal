"""Gesto lateral para revelar a exclusão de uma linha."""

from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtWidgets import QApplication, QLabel, QStyle, QTableWidget, QToolButton


class GradeLancamentos(QTableWidget):
    excluirSolicitado = Signal(int)
    largura_acao = 52

    def __init__(self, linhas, colunas):
        super().__init__(linhas, colunas)
        self.pode_excluir = lambda linha: False
        self._linha = -1
        self._inicio = None
        self._area = QRect()
        self._deslocamento = 0
        self._imagem = QLabel(self.viewport())
        self._imagem.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._imagem.hide()
        self._lixeira = QToolButton(self.viewport())
        self._lixeira.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon))
        self._lixeira.setAccessibleName("Excluir lançamento")
        self._lixeira.setToolTip("Excluir lançamento")
        self._lixeira.setStyleSheet("QToolButton { background: #9e303b; border: 1px solid #d8757d; }"
                                    "QToolButton:hover, QToolButton:focus { background: #be414d; }")
        self._lixeira.clicked.connect(self._solicitar_exclusao)
        self._lixeira.hide()
        self.verticalScrollBar().valueChanged.connect(self.fechar_lixeira)
        self.horizontalScrollBar().valueChanged.connect(self.fechar_lixeira)

    def fechar_lixeira(self):
        self._linha = -1
        self._inicio = None
        self._deslocamento = 0
        self._imagem.hide()
        self._imagem.clear()
        self._lixeira.hide()

    def _solicitar_exclusao(self):
        linha = self._linha
        self.fechar_lixeira()
        if linha >= 0:
            self.excluirSolicitado.emit(linha)

    def mousePressEvent(self, evento):
        self.fechar_lixeira()
        super().mousePressEvent(evento)
        if evento.button() == Qt.MouseButton.LeftButton:
            posicao = evento.position().toPoint()
            linha = self.rowAt(posicao.y())
            if self.indexAt(posicao).isValid() and self.pode_excluir(linha):
                self._linha = linha
                self._inicio = posicao

    def mouseMoveEvent(self, evento):
        if self._inicio is None:
            super().mouseMoveEvent(evento)
            return
        delta = evento.position().toPoint() - self._inicio
        distancia = QApplication.startDragDistance()
        if not self._deslocamento:
            if abs(delta.y()) >= distancia and abs(delta.y()) >= abs(delta.x()):
                self.fechar_lixeira()
                super().mouseMoveEvent(evento)
                return
            if -delta.x() < distancia:
                return
            self._area = QRect(0, self.rowViewportPosition(self._linha),
                               self.viewport().width(), self.rowHeight(self._linha))
            self._area = self._area.intersected(self.viewport().rect())
            self._imagem.setPixmap(self.viewport().grab(self._area))
            self._lixeira.setGeometry(self._area.right() - self.largura_acao + 1, self._area.top(),
                                      self.largura_acao, self._area.height())
        self._mostrar_deslocamento(max(1, min(self.largura_acao, -delta.x())))

    def _mostrar_deslocamento(self, distancia):
        self._deslocamento = distancia
        self._lixeira.show()
        self._imagem.setGeometry(self._area.translated(-distancia, 0))
        self._imagem.show()
        self._imagem.raise_()

    def mouseReleaseEvent(self, evento):
        super().mouseReleaseEvent(evento)
        if evento.button() == Qt.MouseButton.LeftButton and self._inicio is not None:
            if self._deslocamento >= self.largura_acao // 2:
                self._inicio = None
                self._mostrar_deslocamento(self.largura_acao)
            else:
                self.fechar_lixeira()

    def resizeEvent(self, evento):
        self.fechar_lixeira()
        super().resizeEvent(evento)

    def keyPressEvent(self, evento):
        if evento.key() == Qt.Key.Key_Escape and self._linha >= 0:
            self.fechar_lixeira()
            evento.accept()
            return
        super().keyPressEvent(evento)
