"""Animação 2D e captura de áudio da conversa com o Paru."""

from io import BytesIO
from pathlib import Path
import wave

from PySide6.QtCore import QRectF, QTimer, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtMultimedia import QAudioFormat, QAudioSource, QMediaDevices
from PySide6.QtWidgets import QWidget


PASTA = Path(__file__).with_name("assets")
MOMENTANEOS = {"resposta", "despesa", "receita", "saindo-escuta"}


def _sequencia(nome, indices, tempos):
    return tuple((f"{nome}-{indice:02d}.png", tempo) for indice, tempo in zip(indices, tempos, strict=True))


LENDO = _sequencia("lendo", (1, 2, 3, 2), (180, 150, 180, 150))
OCULOS = _sequencia("oculos", (1, 2, 3, 4, 5, 6, 7, 8, 6, 4, 2),
                   (120, 90, 80, 80, 90, 150, 190, 140, 95, 85, 90))
PONTOS = _sequencia("escrevendo", (1, 2, 3), (350, 350, 350))
GIRO = _sequencia("giro", range(1, 9), (320, 160, 180, 100, 80, 100, 120, 340))
ESCUTA = _sequencia("escuta", range(1, 8), (140, 100, 110, 120, 210, 600, 600))
FALA = _sequencia("fala", (1, 2, 3, 2, 4, 3, 1), (135, 95, 115, 80, 135, 100, 155))
SAUDACAO = _sequencia("saudacao", range(1, 5), (130, 140, 190, 160))
SEQUENCIAS = {
    "digitando": LENDO * 3 + OCULOS,
    "escrevendo": PONTOS * 3 + GIRO,
    "ouvindo": ESCUTA,
    "saindo-escuta": _sequencia("escuta", (8, 3, 2, 1), (90, 75, 70, 85)),
    "falando": FALA,
    "resposta": SAUDACAO,
    "despesa": _sequencia("despesa", range(1, 9), (180, 120, 140, 100, 80, 120, 170, 280)),
    "receita": _sequencia("receita", range(1, 9), (180, 150, 160, 130, 130, 170, 190, 290)),
}


class RetratoParu(QWidget):
    def __init__(self, reduzir, pai=None):
        super().__init__(pai)
        self.setAccessibleName("Paru com seu cifrão dourado")
        self.setMinimumHeight(170)
        self.setMaximumHeight(240)
        self.reduzir = reduzir
        self._estado = "repouso"
        self._depois = "repouso"
        self._indice = 0
        self._cache = {}
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._avancar)
        self.tema("claro")

    def tema(self, tema):
        self._tema = tema
        self._mostrar()

    def definir_movimento_reduzido(self, reduzir):
        self.reduzir = reduzir
        self._timer.stop()
        self._mostrar()

    def reagir(self, estado):
        if self._estado in ("despesa", "receita") and estado in ("falando", "repouso") and self._timer.isActive():
            self._depois = estado
            return
        if estado == self._estado:
            return
        if (self._estado == "ouvindo" and estado in ("escrevendo", "repouso")
                and self._indice >= 4 and not self.reduzir and self.isVisible()):
            self._estado, self._depois = "saindo-escuta", estado
            self._indice = 0
            self._mostrar()
            return
        self._estado = estado
        self._depois = "repouso"
        self._indice = 0
        self._mostrar()

    def _sequencia_atual(self):
        return PONTOS if self._estado == "pensando" else SEQUENCIAS.get(self._estado, ())

    def _avancar(self):
        sequencia = self._sequencia_atual()
        if not sequencia:
            return
        self._indice += 1
        if self._indice >= len(sequencia):
            if self._estado in MOMENTANEOS:
                self._estado = self._depois
                self._depois = "repouso"
                self._indice = 0
            elif self._estado == "ouvindo":
                self._indice = len(sequencia) - 2
            elif self._estado == "escrevendo":
                self._indice = 0
                self._estado = "pensando"
            else:
                self._indice = 0
        self._mostrar()

    def _mostrar(self):
        self._timer.stop()
        sequencia = self._sequencia_atual()
        if sequencia:
            indice = 5 if self.reduzir and self._estado == "ouvindo" else self._indice
            nome, duracao = sequencia[indice]
        else:
            nome, duracao = "oculos-01.png", 0
        chave = self._tema, nome
        if chave not in self._cache:
            caminho = PASTA / "paru-2d" / f"tema-{self._tema}" / nome
            imagem = QPixmap(str(caminho))
            if imagem.isNull():
                imagem = QPixmap(str(PASTA / f"paru-{self._tema}.png"))
            self._cache[chave] = imagem
        self.imagem = self._cache[chave]
        self.update()
        if self.isVisible() and not self.reduzir and duracao:
            self._timer.start(duracao)

    def showEvent(self, evento):
        super().showEvent(evento)
        self._mostrar()

    def hideEvent(self, evento):
        self._timer.stop()
        super().hideEvent(evento)

    def paintEvent(self, evento):
        if self.imagem.isNull():
            return
        largura = max(1, self.width() - 12)
        altura = max(1, self.height() - 12)
        tamanho = self.imagem.size().scaled(largura, altura, Qt.AspectRatioMode.KeepAspectRatio)
        destino = QRectF((self.width() - tamanho.width()) / 2, (self.height() - tamanho.height()) / 2,
                         tamanho.width(), tamanho.height())
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        pintor.drawPixmap(destino, self.imagem, QRectF(self.imagem.rect()))


class GravacaoParu:
    def __init__(self, pai, concluir):
        self.pai = pai
        self.fonte = None
        self.pcm = bytearray()
        self.limite = QTimer(pai)
        self.limite.setSingleShot(True)
        self.limite.timeout.connect(concluir)

    def iniciar(self):
        entrada = QMediaDevices.defaultAudioInput()
        if entrada.isNull():
            raise ValueError("Nenhum microfone disponível.")
        formato = entrada.preferredFormat()
        formato.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        if not entrada.isFormatSupported(formato):
            raise ValueError("O formato de gravação do microfone é incompatível.")
        self.pcm.clear()
        self.fonte = QAudioSource(entrada, formato, self.pai)
        self.dispositivo = self.fonte.start()
        if self.dispositivo is None:
            self.cancelar()
            raise ValueError("Não consegui abrir o microfone.")
        self.dispositivo.readyRead.connect(self._ler)
        self.limite.start(30000)

    def _ler(self):
        if self.fonte is not None:
            self.pcm.extend(bytes(self.dispositivo.readAll()))

    def cancelar(self):
        self.limite.stop()
        if self.fonte is not None:
            fonte, self.fonte = self.fonte, None
            fonte.stop()
            fonte.deleteLater()
        self.pcm.clear()

    def encerrar(self):
        if self.fonte is None:
            return b""
        self._ler()
        formato = self.fonte.format()
        canais = formato.channelCount()
        taxa = formato.sampleRate()
        pcm = bytes(self.pcm)
        self.cancelar()
        if len(pcm) < canais * taxa // 2:
            return b""
        arquivo = BytesIO()
        with wave.open(arquivo, "wb") as wav:
            wav.setnchannels(canais)
            wav.setsampwidth(2)
            wav.setframerate(taxa)
            wav.writeframes(pcm)
        return arquivo.getvalue()
