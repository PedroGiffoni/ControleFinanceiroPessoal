"""Cliente assíncrono da Bot API para o aplicativo Qt."""

import json
import re

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest


def token_valido(token: str) -> bool:
    return bool(re.fullmatch(r"[0-9]{5,20}:[A-Za-z0-9_-]{20,100}", token))


class TelegramAPI(QObject):
    recebido = Signal(dict)
    estado = Signal(str)

    def __init__(self, pai=None):
        super().__init__(pai)
        self.rede = QNetworkAccessManager(self)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._consultar)
        self.token = ""
        self.offset = None
        self.pendentes = set()

    def iniciar(self, token: str):
        self.parar()
        self.token = token
        self.estado.emit("Conectando ao Telegram…")
        self._consultar()

    def parar(self):
        self.timer.stop()
        self.token = ""
        self.offset = None
        for resposta in tuple(self.pendentes):
            resposta.abort()
        self.estado.emit("Agente desligado.")

    def _post(self, metodo, payload, retorno):
        if not self.token:
            return
        req = QNetworkRequest(QUrl(f"https://api.telegram.org/bot{self.token}/{metodo}"))
        req.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json")
        req.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute, QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        req.setTransferTimeout(32000)
        resposta = self.rede.post(req, json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        self.pendentes.add(resposta)

        def terminar():
            self.pendentes.discard(resposta)
            try:
                if resposta.error() == QNetworkReply.NetworkError.OperationCanceledError or not self.token:
                    return
                status = resposta.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
                dados = {}
                if resposta.error() == QNetworkReply.NetworkError.NoError and status == 200:
                    try:
                        dados = json.loads(bytes(resposta.readAll()))
                    except ValueError:
                        pass
                retorno(status, dados)
            finally:
                resposta.deleteLater()

        resposta.finished.connect(terminar)

    def _consultar(self):
        dados = {"timeout": 20, "allowed_updates": ["message"], "limit": 25}
        if self.offset is not None:
            dados["offset"] = self.offset
        self._post("getUpdates", dados, self._processar)

    def _processar(self, status, dados):
        if not dados.get("ok"):
            if status in (401, 404, 409):
                self.parar()
                self.estado.emit("Conexão recusada. Confira o token e desligue outros agentes ou webhooks do mesmo bot.")
                return
            self.estado.emit("Telegram indisponível. Tentando novamente…")
            self.timer.start(5000)
            return
        self.estado.emit("Conectado ao Telegram.")
        for update in dados["result"]:
            self.recebido.emit(update)
            self.offset = update["update_id"] + 1
        self.timer.start(200)

    def enviar(self, chat: int, texto: str, ao_entregar=None):
        def confirmar(_status, dados):
            if not dados.get("ok"):
                self.estado.emit("A resposta não foi entregue ao Telegram.")
            if ao_entregar is not None:
                ao_entregar(bool(dados.get("ok")))

        self._post("sendMessage", {"chat_id": chat, "text": texto[:4000]}, confirmar)
