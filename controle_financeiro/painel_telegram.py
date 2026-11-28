"""Configuração local do bot e acompanhamento da conexão."""

from collections import deque
from datetime import date, timedelta
from hashlib import sha256

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .config_local import ler_env
from .agente_telegram import AgenteTelegram
from .assistente import _brl, muda_so_periodo
from .cartoes import faturas
from .fluxo import _lancamentos_proprios
from .gemini import Gemini, chave_gemini, contexto_gemini
from .telegram_api import TelegramAPI, token_valido


class PainelTelegram(QWidget):
    def __init__(self, preferencias, base_atual, salvar, pai=None, *, caminho_base=""):
        super().__init__(pai)
        self.preferencias = preferencias
        self.base_atual = base_atual
        self.salvar = salvar
        chave = sha256(str(caminho_base).casefold().encode("utf-8")).hexdigest()
        self.configuracao_base = f"telegram/bases/{chave}"
        self.conexao_confirmada = False
        self.agente = None
        self.api = TelegramAPI(self)
        self.api.recebido.connect(self._receber)
        self.api.estado.connect(self._estado)
        self.modelo = Gemini(self)
        self.modelo.conversa_concluida.connect(self._conversa_interpretada)
        self.modelo.texto_consulta.connect(self._redacao_telegram)
        self.consultas = deque()
        self.consulta_ativa = None
        self.historico_gemini = []
        self.resposta_cancelada = None

        layout = QVBoxLayout(self)
        titulo = QLabel("AnotaBot · Telegram")
        titulo.setObjectName("tituloPainel")
        layout.addWidget(titulo)
        ajuda = QLabel("O AnotaBot conecta automaticamente pelo .env. Mantenha o Conta Certa aberto no Windows.")
        ajuda.setWordWrap(True)
        layout.addWidget(ajuda)
        nota_modelo = QLabel("Com GEMINI_API_KEY no .env, o Gemini interpreta consultas e prepara "
                            "receitas, despesas, edições e baixas para confirmar no Telegram.")
        nota_modelo.setWordWrap(True)
        layout.addWidget(nota_modelo)
        self.lembretes = QCheckBox("Enviar lembrete diário de contas e faturas dos próximos três dias")
        chave_lembretes = f"{self.configuracao_base}/lembretes"
        self.lembretes.setChecked(preferencias.value(chave_lembretes, False, bool))
        self.lembretes.toggled.connect(lambda ativo: preferencias.setValue(chave_lembretes, ativo))
        layout.addWidget(self.lembretes)
        self._enviando_lembrete = False
        self._verificar_lembretes = QTimer(self)
        self._verificar_lembretes.timeout.connect(self._enviar_lembrete)
        self._verificar_lembretes.start(60000)
        acoes = QHBoxLayout()
        self.iniciar = QPushButton("Conectar agente")
        self.iniciar.setObjectName("principal")
        self.iniciar.clicked.connect(self._iniciar)
        self.parar = QPushButton("Desconectar")
        self.parar.clicked.connect(self.api.parar)
        self.parar.setEnabled(False)
        acoes.addWidget(self.iniciar)
        acoes.addWidget(self.parar)
        acoes.addStretch()
        layout.addLayout(acoes)
        self.situacao = QLabel("Agente desligado.")
        self.situacao.setWordWrap(True)
        layout.addWidget(self.situacao)
        layout.addStretch()
        QTimer.singleShot(0, self, self._iniciar)

    def _estado(self, texto):
        conectado = bool(self.api.token)
        self.iniciar.setEnabled(not conectado)
        self.parar.setEnabled(conectado)
        self.situacao.setText(texto)
        if not conectado:
            self.conexao_confirmada = False
            self._enviando_lembrete = False
            self.consultas.clear()
        elif texto == "Conectado ao Telegram." and not self.conexao_confirmada:
            self.conexao_confirmada = True

    def _enviar_lembrete(self):
        if (not self.lembretes.isChecked() or not self.conexao_confirmada or
                not self.agente or not self.agente.conta or self._enviando_lembrete):
            return
        hoje = date.today()
        chave = f"{self.configuracao_base}/lembrete/{self.agente.conta}"
        if self.preferencias.value(chave, "", str) == hoje.isoformat():
            return
        base = self.base_atual()
        fim = hoje + timedelta(days=3)
        despesas = [
            (item.data, item.descricao, item.previsto_liquido_centavos or 0)
            for item in _lancamentos_proprios(base, hoje, fim)
            if item.tipo == "Despesa" and not item.cancelado and item.realizado_centavos is None
        ]
        nomes = {item.id: item.nome for item in base.cartoes}
        despesas.extend((item.vencimento, f"Fatura {nomes.get(item.cartao_id, 'Cartão')}", item.saldo_centavos)
                        for item in faturas(base, ate=hoje, horizonte=fim) if hoje <= item.vencimento <= fim)
        linhas = [f"{dia:%d/%m} · {nome[:80]} · {_brl(valor)}"
                  for dia, nome, valor in sorted(despesas) if valor > 0]
        if not linhas:
            return
        self._enviando_lembrete = True

        def confirmar(entregue):
            self._enviando_lembrete = False
            if entregue:
                self.preferencias.setValue(chave, hoje.isoformat())

        texto = "Contas e faturas a vencer\n" + "\n".join(linhas[:25])
        if len(linhas) > 25:
            texto += f"\nMais {len(linhas) - 25} no aplicativo."
        self.api.enviar(self.agente.conta, texto, confirmar)

    def _iniciar(self):
        env = ler_env()
        token = env.get("TELEGRAM_BOT_TOKEN", "")
        conta = env.get("TELEGRAM_USER_ID", "")
        if not token_valido(token):
            self.situacao.setText("Defina um TELEGRAM_BOT_TOKEN válido no .env.")
            return
        if conta and (not conta.isascii() or not conta.isdecimal() or len(conta) > 16 or int(conta) <= 0):
            self.situacao.setText("TELEGRAM_USER_ID deve conter o seu ID numérico do Telegram.")
            return
        self.agente = AgenteTelegram(int(conta or 0), token.split(":", 1)[0], self.base_atual, self.salvar)
        self.historico_gemini.clear()
        self.api.iniciar(token)


    def _receber(self, update):
        conversar = self._enfileirar_acao if chave_gemini() else None
        resultado = self.agente.receber(update, date.today(), propor=conversar, conversar=conversar)
        if resultado is not None:
            if resultado[1] == "Rascunho cancelado.":
                self.consultas.clear()
                self.resposta_cancelada = self.consulta_ativa
            self.api.enviar(*resultado)

    def _enfileirar_acao(self, texto, hoje, codigo):
        if len(self.consultas) >= 5:
            self.api.enviar(self.agente.conta, "Ainda estou respondendo suas consultas. Tente novamente em instantes.")
            return
        self.consultas.append((self.agente, texto, hoje, codigo))
        self._interpretar_proxima()

    def _interpretar_proxima(self):
        if self.consulta_ativa is not None or not self.consultas or not self.api.token:
            return
        self.consulta_ativa = self.consultas.popleft()
        agente, texto, hoje, codigo = self.consulta_ativa
        chave = chave_gemini()
        if chave:
            if muda_so_periodo(texto, agente.anterior):
                self._conversa_interpretada({"tipo": "consulta", "consulta": texto}, "")
                return
            self.modelo.conversar(chave, texto, {
                "hoje": hoje.isoformat(),
                "periodo_selecionado": {"ano": hoje.year, "mes": hoje.month},
                "ultima_consulta": contexto_gemini(agente.anterior),
                "historico": self.historico_gemini[-8:],
            })
        else:
            self._conversa_interpretada(None, "Defina GEMINI_API_KEY no arquivo .env do Conta Certa.")

    def _conversa_interpretada(self, dados, erro):
        ativa = self.consulta_ativa
        agente, texto, hoje, codigo = ativa
        self.consulta_ativa = None
        if ativa is self.resposta_cancelada:
            self.resposta_cancelada = None
            self._interpretar_proxima()
            return
        if agente is self.agente and self.api.token:
            if erro:
                if agente.pedido_acao == codigo:
                    agente.pedido_acao = None
                    resposta = erro
                else:
                    resposta = agente.consultar(texto, hoje) + "\n\n" + erro
            else:
                self.historico_gemini.append({"papel": "usuario", "texto": texto})
                tipo = dados["tipo"]
                if tipo == "acao":
                    agente.pedido_acao = codigo
                    resposta = agente.propor(dados["acao"], hoje, codigo)
                elif tipo == "consulta":
                    agente.pedido_acao = None
                    consulta = dados["consulta"]
                    self.historico_gemini.append({"papel": "consulta_local", "texto": consulta})
                    resposta = agente.consultar(texto, hoje, consulta)
                    self.historico_gemini[:] = self.historico_gemini[-8:]
                    self.consulta_ativa = ativa
                    self.modelo.redigir_consulta(chave_gemini(), texto, resposta, contexto_gemini(agente.anterior))
                    return
                else:
                    agente.pedido_acao = None
                    resposta = dados["resposta"]
                    self.historico_gemini.append({"papel": "paru", "texto": resposta[:600]})
                self.historico_gemini[:] = self.historico_gemini[-8:]
            self.api.enviar(agente.conta, resposta)
        self._interpretar_proxima()

    def _redacao_telegram(self, resposta):
        ativa = self.consulta_ativa
        self.consulta_ativa = None
        if ativa is self.resposta_cancelada:
            self.resposta_cancelada = None
        elif ativa and ativa[0] is self.agente and self.api.token:
            self.api.enviar(self.agente.conta, resposta)
        self._interpretar_proxima()
