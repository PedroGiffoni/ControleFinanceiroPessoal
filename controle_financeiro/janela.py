from __future__ import annotations

import argparse
import json
import sys
from calendar import monthrange
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QLocale, QSettings, QSignalBlocker, QSize, QTimer, Qt
from PySide6.QtGui import QAction, QCloseEvent, QColor, QFont, QIcon, QKeySequence, QPalette, QShortcut
from PySide6.QtTextToSpeech import QTextToSpeech
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QGridLayout,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import fluxo
from .acordos import origens_historicas
from .divisoria import DivisoriaRecolhivel
from .grade_lancamentos import GradeLancamentos
from .dados import Abertura, Base, Lancamento, MovimentoInvestimento, Pendencia, Repositorio, caminho_padrao
from .formularios import Formulario, seletor_categoria, valor_editavel
from .valores import centavos
from .inicializacao import atalho_inicializacao, configurar_inicializacao
from .movimento import Transicao, sistema_prefere_reducao
from .painel_cartoes import PainelCartoes, PainelFaturas
from .painel_acordos import abrir_acordo, mostrar_acordos
from .assistente import Consulta, muda_so_periodo, responder
from .acoes_assistente import pede_acao, preparar
from .paru import GravacaoParu, RetratoParu
from .gemini import Gemini, chave_gemini, contexto_gemini
from .painel_telegram import PainelTelegram
from .cartoes import cartao_na_data, lancamentos_cartao, primeiro_vencimento, registrar_compra
from .painel_dashboard import Barras, PainelDashboard, _painel_relatorio
from .painel_planejamento import PainelPlanejamento
from .dashboard import calcular_totais, evolucao
from .revisao import filtrar_pendencias, sugerir_revisao


MESES = (
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
)
TEMAS = {
    "claro": {
        "fundo": "#F3F7FB",
        "painel": "#FFFFFF",
        "realce": "#E1EDF8",
        "borda": "#C5D5E4",
        "acao": "#24577F",
        "sobre_acao": "#FFFFFF",
        "texto": "#132535",
        "secundario": "#486074",
        "receita": "#176147",
        "despesa": "#9F3146",
        "fundo_receita": "#E8F5ED",
        "fundo_despesa": "#FBEDEF",
    },
    "escuro": {
        "fundo": "#191D2D",
        "painel": "#262B40",
        "realce": "#1D3146",
        "borda": "#344D62",
        "acao": "#F4C556",
        "sobre_acao": "#0A0D12",
        "texto": "#EEF4FA",
        "secundario": "#A8B9CA",
        "receita": "#85D6AF",
        "despesa": "#FFACB5",
        "fundo_receita": "#18342D",
        "fundo_despesa": "#39252E",
    },
}

TIPOS = (("Despesa", "Despesa"), ("Receita", "Receita"))
ESSENCIALIDADE = (("Selecione", None), ("Essencial", True), ("Não essencial", False))
FORMAS_DIRETAS = (("Selecione", ""), ("Pix", "Pix"), ("Dinheiro", "Dinheiro"), ("Débito", "Débito"),
                  ("Cartão de crédito", "Cartão de crédito"), ("Outra", "Outra"))


def moeda(centavos: int | None) -> str:
    if centavos is None:
        return "—"
    reais, resto = divmod(abs(centavos), 100)
    sinal = "−" if centavos < 0 else ""
    return f"{sinal}R$ {reais:,}".replace(",", ".") + f",{resto:02d}"


def data_br(valor: date | None) -> str:
    return valor.strftime("%d/%m/%Y") if valor else "—"


def situacao_visual(item: Lancamento, hoje: date) -> tuple[str, tuple[str, str] | None]:
    if item.cancelado or item.status == "Cancelado":
        return item.status, None
    if item.renegociado_centavos:
        return item.status, ("#38567C", "#FFFFFF")
    parcial = item.status == "Em fatura parcialmente paga"
    if not parcial and (item.realizado_centavos is not None or item.status in {"Pago", "Recebido", "Realizado"}):
        return item.status, ("#167047", "#FFFFFF")
    if item.data < hoje:
        return ("Parcialmente paga · vencida" if parcial else "Vencido"), ("#B32038", "#FFFFFF")
    rotulo = item.status if parcial else ("A receber" if item.tipo == "Receita" else "Aguardando pagamento")
    return rotulo, ("#F3B423", "#241A03")


def dados_da_pendencia(texto: str) -> str:
    try:
        colunas = json.loads(texto)
    except ValueError:
        return texto
    if not isinstance(colunas, dict) or not all(isinstance(celula, dict) for celula in colunas.values()):
        return texto
    linhas = []
    for coluna, celula in colunas.items():
        cabecalho = celula.get("cabecalho")
        rotulo = f"{coluna} · {cabecalho}" if cabecalho else coluna
        valor = celula.get("valor")
        if isinstance(valor, (dict, list)):
            valor = json.dumps(valor, ensure_ascii=False)
        linhas.append(f"{rotulo} — {valor if valor is not None else '—'}")
        if "valor_em_cache" in celula and celula["valor_em_cache"] is not None:
            linhas.append(f"    Valor calculado — {celula['valor_em_cache']}")
    return "\n".join(linhas)


def tabela(headers: tuple[str, ...], colunas_elasticas: tuple[int, ...],
           tipo_grade: type[QTableWidget] = QTableWidget) -> QTableWidget:
    grade = tipo_grade(0, len(headers))
    grade.setHorizontalHeaderLabels(headers)
    grade.verticalHeader().hide()
    grade.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    grade.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    grade.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    grade.setAlternatingRowColors(True)
    grade.setWordWrap(False)
    grade.verticalHeader().setDefaultSectionSize(34)
    cabecalho = grade.horizontalHeader()
    cabecalho.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    for coluna in colunas_elasticas:
        cabecalho.setSectionResizeMode(coluna, QHeaderView.ResizeMode.Stretch)
    return grade


def preencher_linha(grade: QTableWidget, linha: int, valores: tuple[str, ...]) -> None:
    for coluna, valor in enumerate(valores):
        item = QTableWidgetItem(valor)
        item.setToolTip(valor)
        grade.setItem(linha, coluna, item)


class Janela(QMainWindow):
    def __init__(self, repositorio: Repositorio, base: Base, preferencias: QSettings):
        super().__init__()
        self.repositorio = repositorio
        self.base = base
        self.preferencias = preferencias
        self.reduzir_movimento = preferencias.value("aparencia/reduzir_movimento", sistema_prefere_reducao(), bool)
        self.transicao = Transicao(self)
        self.rascunhos: dict[str, str] = {}
        self.visiveis: list[Lancamento] = []
        self.pendencias_visiveis: list[Pendencia] = []
        self.tema = "claro"

        self.setWindowTitle("Conta Certa")
        self.setWindowIcon(QIcon(str(Path(__file__).with_name("assets") / "conta-certa.ico")))
        self.resize(1280, 780)
        self.setMinimumSize(820, 520)
        self._montar_interface()
        self._carregar_anos()
        self._atualizar_listas()

        estilo = QApplication.styleHints()
        estilo.colorSchemeChanged.connect(self._acompanhar_windows)
        escolha = preferencias.value("aparencia/tema", "", str)
        if escolha in TEMAS:
            self._aplicar_tema(escolha)
        else:
            self._acompanhar_windows(estilo.colorScheme())

    def _montar_interface(self) -> None:
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(14)
        self.setCentralWidget(central)

        topo = QHBoxLayout()
        topo.setSpacing(10)
        simbolo = QLabel()
        simbolo.setPixmap(self.windowIcon().pixmap(QSize(32, 32), self.devicePixelRatioF()))
        topo.addWidget(simbolo)
        titulo = QLabel("Conta Certa")
        titulo.setObjectName("titulo")
        topo.addWidget(titulo, 1)
        self.botao_tema = QPushButton()
        self.botao_tema.clicked.connect(self._alternar_tema)
        topo.addWidget(self.botao_tema)
        layout.addLayout(topo)

        lateral = QWidget()
        self.filtros_laterais = lateral
        lateral.setObjectName("filtrosLaterais")
        lateral.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        lateral.setMinimumWidth(172)
        lateral.setMaximumWidth(280)
        filtros = QVBoxLayout(lateral)
        filtros.setContentsMargins(12, 14, 12, 14)
        filtros.setSpacing(6)
        titulo_filtros = QLabel("Filtros do período")
        titulo_filtros.setObjectName("tituloPainel")
        filtros.addWidget(titulo_filtros)
        hoje = date.today()
        self.ano = QComboBox()
        self.mes = QComboBox()
        self.mes.addItems(MESES)
        self.mes.setCurrentIndex(hoje.month - 1)
        self.tipo = QComboBox()
        for rotulo, valor in (("Todos", ""), ("Gastos", "Despesa"), ("Entradas", "Receita")):
            self.tipo.addItem(rotulo, valor)
        self.situacao = QComboBox()
        for rotulo in ("Todas", "A pagar", "Pago", "A receber", "Recebido", "Baixas sem data"):
            self.situacao.addItem(rotulo)
        self.visao = QComboBox()
        self.visao.addItems(("Por vencimento", "Por data da baixa"))
        self.dia = QComboBox()
        for rotulo, seletor in (("&Ano", self.ano), ("&Mês", self.mes), ("Dia", self.dia),
                                ("&Tipo", self.tipo), ("Situação", self.situacao), ("Data", self.visao)):
            label = QLabel(rotulo)
            label.setObjectName("rotuloIndicador")
            label.setBuddy(seletor)
            filtros.addWidget(label)
            filtros.addWidget(seletor)
        filtros.addStretch()

        self.abas = QTabWidget()
        self.abas.setDocumentMode(True)
        self.grade = tabela(
            ("Data", "Tipo", "Descrição", "Previsto", "Realizado", "Situação", "Categoria", "Pagamento"),
            (2,),
            GradeLancamentos,
        )
        self.grade.pode_excluir = self._pode_excluir_linha
        self.grade.excluirSolicitado.connect(self._excluir_linha)
        self.grade.setAccessibleName("Lançamentos do mês")
        self.sem_lancamentos = QWidget()
        estado_vazio = QVBoxLayout(self.sem_lancamentos)
        estado_vazio.addStretch()
        self.mensagem_vazia = QLabel()
        self.mensagem_vazia.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mensagem_vazia.setWordWrap(True)
        estado_vazio.addWidget(self.mensagem_vazia)
        self.ultimo_mes = QPushButton("Ir para o último mês com lançamentos")
        self.ultimo_mes.clicked.connect(self._abrir_ultimo_mes)
        estado_vazio.addWidget(self.ultimo_mes, alignment=Qt.AlignmentFlag.AlignHCenter)
        estado_vazio.addStretch()
        self.descricao = QLineEdit()
        self.descricao.setPlaceholderText("Selecione um lançamento na lista")
        self.descricao.setClearButtonEnabled(True)
        label_descricao = QLabel("&Descrição")
        label_descricao.setBuddy(self.descricao)
        edicao = QHBoxLayout()
        edicao.addWidget(label_descricao)
        edicao.addWidget(self.descricao, 1)
        lancamentos = QWidget()
        layout_lancamentos = QVBoxLayout(lancamentos)
        layout_lancamentos.setContentsMargins(0, 10, 0, 0)
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        self.resumo.setObjectName("resumo")
        indicadores = QWidget()
        self.indicadores = indicadores
        indicadores.setObjectName("indicadores")
        indicadores.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        faixa = QGridLayout(indicadores)
        faixa.setContentsMargins(18, 14, 18, 15)
        faixa.setSpacing(18)
        self.valores_resumo = []
        self.rotulos_resumo = []
        self.saldo_anterior = 0
        titulos = ("Saldo do mês anterior", "Saldo atual",
                   "Receitas previstas", "Despesas previstas", "Saldo previsto",
                   "Receitas realizadas", "Despesas realizadas", "Saldo realizado")
        for indice, titulo in enumerate(titulos):
            grupo = QVBoxLayout()
            grupo.setSpacing(4)
            rotulo = QLabel(titulo)
            rotulo.setObjectName("rotuloIndicador")
            valor = QLabel("—")
            valor.setObjectName("saldoDestaque" if indice < 2 else "valorIndicador")
            valor.setAccessibleName(titulo)
            grupo.addWidget(rotulo)
            grupo.addWidget(valor)
            if indice < 2:
                faixa.addLayout(grupo, 0, indice * 3, 1, 3)
            else:
                linha, coluna = divmod(indice - 2, 3)
                faixa.addLayout(grupo, linha + 1, coluna * 2, 1, 2)
            self.valores_resumo.append(valor)
            self.rotulos_resumo.append(rotulo)
        for coluna in range(6):
            faixa.setColumnStretch(coluna, 1)
        layout_lancamentos.addWidget(indicadores)
        layout_lancamentos.addWidget(self.resumo)
        acoes = QHBoxLayout()
        novo = QPushButton("Novo lançamento")
        novo.setObjectName("principal")
        novo.clicked.connect(lambda: self._formulario_lancamento())
        acoes.addWidget(novo)
        self.editar = QAction("Editar", self)
        self.editar.triggered.connect(self._editar_selecionado)
        self.mudar_forma = QAction("Forma de pagamento", self)
        self.mudar_forma.triggered.connect(self._mudar_forma_pagamento)
        self.baixar = QAction("Dar baixa", self)
        self.baixar.triggered.connect(lambda: self._formulario_baixa())
        recorrencias = QPushButton("Recorrências")
        menu_recorrencia = QMenu(recorrencias)
        menu_recorrencia.addAction("Cadastrar cobrança ou receita recorrente", self._nova_recorrencia)
        self.acao_alterar_recorrencia = QAction("Ajustar ocorrência selecionada", self)
        self.acao_alterar_recorrencia.triggered.connect(self._alterar_recorrencia)
        self.acao_encerrar_recorrencia = QAction("Encerrar a partir deste mês", self)
        self.acao_encerrar_recorrencia.triggered.connect(self._cancelar_recorrencia)
        recorrencias.setMenu(menu_recorrencia)
        acoes.addWidget(recorrencias)
        self.estornar = QAction("Estornar despesa", self)
        self.estornar.triggered.connect(lambda: self._formulario_baixa(estorno=True))
        self.cancelar_baixa = QAction("Cancelar baixa", self)
        self.cancelar_baixa.triggered.connect(self._cancelar_baixa_selecionada)
        faturas = QPushButton("Faturas e pagamentos")
        faturas.clicked.connect(self._abrir_faturas)
        acoes.addWidget(faturas)
        renegociar = QPushButton("Renegociar dívida")
        renegociar.clicked.connect(lambda: abrir_acordo(self))
        acoes.addWidget(renegociar)
        acoes.addStretch()
        self.ver_acordo = QAction("Ver acordo", self)
        self.ver_acordo.triggered.connect(lambda: mostrar_acordos(self, self._lancamento_selecionado()))
        self.divisao_graficos = DivisoriaRecolhivel(
            self.preferencias, "aparencia/graficos_abertos", "gráficos", 325
        )
        painel_graficos, graficos = _painel_relatorio()
        self.titulo_grafico_inicio = QLabel()
        graficos.addWidget(self.titulo_grafico_inicio)
        self.grafico_inicio = Barras("linhas")
        self.grafico_inicio.reduzir_movimento = self.reduzir_movimento
        graficos.addWidget(self.grafico_inicio, 1)
        self.titulo_liquido_inicio = QLabel()
        graficos.addWidget(self.titulo_liquido_inicio)
        self.liquido_inicio = Barras("liquido")
        self.liquido_inicio.reduzir_movimento = self.reduzir_movimento
        graficos.addWidget(self.liquido_inicio, 1)
        painel_detalhes, detalhes = _painel_relatorio()
        titulo_detalhes = QLabel("Detalhamento dos lançamentos")
        titulo_detalhes.setObjectName("tituloPainel")
        detalhes.addWidget(titulo_detalhes)
        detalhes.addLayout(acoes)
        detalhes.addWidget(self.grade, 1)
        detalhes.addWidget(self.sem_lancamentos, 1)
        detalhes.addLayout(edicao)
        self.divisao_graficos.montar(painel_graficos, painel_detalhes, 740)
        layout_lancamentos.addWidget(self.divisao_graficos, 1)
        self.abas.addTab(lancamentos, "Lançamentos")

        self.grade_pendencias = tabela(("Origem", "Data original", "Descrição", "Motivo", "Situação"), (2, 3))
        self.grade_pendencias.setAccessibleName("Fila de revisão do histórico")
        self.sem_pendencias = QLabel("Nenhuma linha de revisão corresponde aos filtros.")
        self.sem_pendencias.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.detalhe_pendencia = QPlainTextEdit()
        self.detalhe_pendencia.setReadOnly(True)
        self.detalhe_pendencia.setMaximumHeight(185)
        self.detalhe_pendencia.setAccessibleName("Dados originais da pendência")
        self.detalhe_pendencia.setPlaceholderText("Selecione uma pendência para ver os dados originais")
        pendencias = QWidget()
        layout_pendencias = QVBoxLayout(pendencias)
        layout_pendencias.setContentsMargins(0, 10, 0, 0)
        filtros_pendencias = QHBoxLayout()
        self.periodo_pendencias = QComboBox()
        self.periodo_pendencias.addItem("Todo o histórico", "historico")
        self.periodo_pendencias.addItem("2025", 2025)
        self.periodo_pendencias.addItem("2026", 2026)
        self.periodo_pendencias.addItem("Mês selecionado", "mes")
        self.situacao_pendencias = QComboBox()
        self.situacao_pendencias.addItem("Aguardando revisão", "")
        self.situacao_pendencias.addItem("Importadas", "Importada")
        self.situacao_pendencias.addItem("Descartadas", "Descartada")
        self.situacao_pendencias.addItem("Todas as situações", "todas")
        self.busca_pendencias = QLineEdit()
        self.busca_pendencias.setPlaceholderText("Descrição, motivo, aba ou linha")
        self.busca_pendencias.setClearButtonEnabled(True)
        for nome, campo in (
            ("Período", self.periodo_pendencias), ("Situação", self.situacao_pendencias),
            ("Buscar", self.busca_pendencias),
        ):
            rotulo = QLabel(nome)
            rotulo.setBuddy(campo)
            filtros_pendencias.addWidget(rotulo)
            filtros_pendencias.addWidget(campo, int(campo is self.busca_pendencias))
        layout_pendencias.addLayout(filtros_pendencias)
        self.contagem_pendencias = QLabel()
        self.contagem_pendencias.setWordWrap(True)
        layout_pendencias.addWidget(self.contagem_pendencias)
        layout_pendencias.addWidget(self.grade_pendencias, 1)
        layout_pendencias.addWidget(self.sem_pendencias, 1)
        layout_pendencias.addWidget(self.detalhe_pendencia)
        acoes_pendencia = QHBoxLayout()
        self.revisar = QPushButton("Conferir e importar")
        self.revisar.clicked.connect(self._revisar_pendencia)
        self.ignorar = QPushButton("Marcar como descartada")
        self.ignorar.clicked.connect(self._ignorar_pendencia)
        acoes_pendencia.addWidget(self.revisar)
        acoes_pendencia.addWidget(self.ignorar)
        acoes_pendencia.addStretch()
        layout_pendencias.addLayout(acoes_pendencia)
        self.abas.addTab(pendencias, "Pendências")
        self.painel_cartoes = PainelCartoes(self._gravar_base)
        self.abas.addTab(self.painel_cartoes, "Cartões")
        self.painel_dashboard = PainelDashboard()
        self.painel_dashboard.arquivo_operacional = self.repositorio.caminho
        self.abas.addTab(self.painel_dashboard, "Dashboard")
        assistente, conversa = _painel_relatorio()
        self.aba_paru = assistente
        titulo_assistente = QLabel("Converse com o Paru")
        titulo_assistente.setObjectName("tituloPainel")
        conversa.addWidget(titulo_assistente)
        guia = QLabel("Pergunte sobre gastos, entradas, faturas ou juros. Ex.: Quanto gastei com supermercado em outubro de 2026?")
        guia.setWordWrap(True)
        conversa.addWidget(guia)
        palco_paru = QHBoxLayout()
        self.retrato_paru = RetratoParu(self.reduzir_movimento)
        palco_paru.addWidget(self.retrato_paru, 1)
        self.balao_paru = QLabel("Oi, eu sou o Paru. O que você quer saber sobre suas finanças?")
        self.balao_paru.setTextFormat(Qt.TextFormat.PlainText)
        self.balao_paru.setWordWrap(True)
        self.balao_paru.setObjectName("balaoParu")
        palco_paru.addWidget(self.balao_paru, 1)
        conversa.addLayout(palco_paru)
        self.historico_consulta = QPlainTextEdit()
        self.historico_consulta.setReadOnly(True)
        self.historico_consulta.setAccessibleName("Respostas do assistente financeiro")
        conversa.addWidget(self.historico_consulta, 1)
        linha = QHBoxLayout()
        self.pergunta_consulta = QLineEdit()
        self.pergunta_consulta.setAccessibleName("Pergunta")
        self.pergunta_consulta.setPlaceholderText("Digite uma pergunta sobre suas finanças")
        self.pergunta_consulta.setMaxLength(350)
        self.pergunta_consulta.returnPressed.connect(self._consultar_assistente)
        self.pergunta_consulta.textEdited.connect(self._digitando_para_paru)
        linha.addWidget(self.pergunta_consulta, 1)
        self.botao_microfone = QPushButton("Gravar áudio")
        self.botao_microfone.setToolTip("O áudio gravado será enviado ao Gemini para transcrição.")
        self.botao_microfone.clicked.connect(self._microfone_paru)
        linha.addWidget(self.botao_microfone)
        self.botao_consultar = QPushButton("Enviar")
        self.botao_consultar.setObjectName("principal")
        self.botao_consultar.clicked.connect(self._consultar_assistente)
        linha.addWidget(self.botao_consultar)
        conversa.addLayout(linha)
        self.botao_ouvir_paru = QPushButton("Ouvir última resposta")
        self.botao_ouvir_paru.setEnabled(False)
        self.botao_ouvir_paru.clicked.connect(self._ouvir_paru)
        conversa.addWidget(self.botao_ouvir_paru, alignment=Qt.AlignmentFlag.AlignLeft)
        self.gravacao_paru = GravacaoParu(self, self._encerrar_gravacao_paru)
        self.transcrevendo_paru = False
        self.enviar_com_voz = False
        self.ultima_fala_paru = ""
        self.voz_paru = None
        self.pausa_digitacao = QTimer(self)
        self.pausa_digitacao.setSingleShot(True)
        self.pausa_digitacao.timeout.connect(lambda: self.retrato_paru.reagir("repouso"))
        self.ultima_consulta = None
        self.consulta_em_curso = None
        self.contexto_paru = []
        self.gemini = Gemini(self)
        self.gemini.concluido.connect(self._resposta_modelo)
        self.gemini.transcrito.connect(self._transcricao_paru)
        self.gemini.acao_proposta.connect(self._acao_paru)
        self.gemini.conversa_concluida.connect(self._conversa_paru)
        self.gemini.texto_consulta.connect(self._redacao_paru)
        self.abas.addTab(assistente, "Assistente")
        self.painel_telegram = PainelTelegram(
            self.preferencias, lambda: self.base, self._gravar_base, self, caminho_base=self.repositorio.caminho,
        )
        self.abas.addTab(self.painel_telegram, "AnotaBot")
        investimentos = QWidget()
        layout_investimentos = QVBoxLayout(investimentos)
        self.resumo_investimentos = QLabel()
        layout_investimentos.addWidget(self.resumo_investimentos)
        novo_investimento = QPushButton("Novo aporte ou resgate")
        novo_investimento.clicked.connect(lambda: self._formulario_investimento())
        layout_investimentos.addWidget(novo_investimento, alignment=Qt.AlignmentFlag.AlignLeft)
        self.grade_investimentos = QTableWidget(0, 4)
        self.grade_investimentos.setHorizontalHeaderLabels(("Data", "Movimento", "Descrição", "Valor"))
        self.grade_investimentos.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.grade_investimentos.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.grade_investimentos.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.grade_investimentos.cellDoubleClicked.connect(
            lambda linha, _: self._formulario_investimento(self.investimentos_visiveis[linha])
        )
        layout_investimentos.addWidget(self.grade_investimentos)
        self.indice_investimentos = self.abas.addTab(investimentos, "Investimentos")
        self.planejamento = PainelPlanejamento(self._gravar_base, self)
        self.indice_planejamento = self.abas.addTab(self.planejamento, "Planejamento")
        self.divisao_filtros = DivisoriaRecolhivel(
            self.preferencias, "aparencia/filtros_abertos", "filtros", 172
        )
        self.divisao_filtros.montar(lateral, self.abas, 1065)
        layout.addWidget(self.divisao_filtros, 1)

        rodape = QHBoxLayout()
        self.status = QLabel()
        self.status.setObjectName("status")
        rodape.addWidget(self.status, 1)
        configuracoes = QPushButton("Configurações")
        menu_configuracoes = QMenu(configuracoes)
        menu_configuracoes.addAction("Saldo inicial", self._configurar_abertura)
        menu_configuracoes.addAction("Importar histórico de 2025 e 2026", self._importar_historico)
        movimento = menu_configuracoes.addAction("Reduzir animações")
        movimento.setCheckable(True)
        movimento.setChecked(self.reduzir_movimento)
        movimento.toggled.connect(self._definir_movimento)
        self.painel_dashboard.definir_movimento_reduzido(self.reduzir_movimento)
        self.inicializacao = menu_configuracoes.addAction("Abrir ao entrar no Windows", self._alternar_inicializacao)
        self.inicializacao.setCheckable(True)
        menu_configuracoes.aboutToShow.connect(self._consultar_inicializacao)
        configuracoes.setMenu(menu_configuracoes)
        rodape.addWidget(configuracoes)
        backup = QPushButton("Criar &backup")
        backup.clicked.connect(self._criar_backup)
        rodape.addWidget(backup)
        restaurar = QPushButton("&Restaurar backup")
        restaurar.clicked.connect(self._restaurar_backup)
        rodape.addWidget(restaurar)
        salvar = QPushButton("&Salvar XLSX")
        salvar.setObjectName("principal")
        salvar.clicked.connect(self._salvar)
        rodape.addWidget(salvar)
        layout.addLayout(rodape)

        self.ano.currentIndexChanged.connect(self._atualizar_listas)
        self.mes.currentIndexChanged.connect(self._atualizar_listas)
        self.tipo.currentIndexChanged.connect(self._atualizar_listas)
        self.dia.currentIndexChanged.connect(self._atualizar_listas)
        self.situacao.currentIndexChanged.connect(self._atualizar_listas)
        self.visao.currentIndexChanged.connect(self._atualizar_listas)
        self.abas.currentChanged.connect(self._atualizar_aba)
        self.abas.currentChanged.connect(self._animar_aba)
        self.grade.currentCellChanged.connect(self._selecionar_lancamento)
        self.grade.cellDoubleClicked.connect(self._editar_lancamento_clicado)
        self.grade.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.grade.customContextMenuRequested.connect(self._menu_lancamento)
        self.grade_pendencias.currentCellChanged.connect(self._selecionar_pendencia)
        self.grade_pendencias.cellDoubleClicked.connect(lambda *_: self._revisar_pendencia())
        self.periodo_pendencias.currentIndexChanged.connect(self._alterar_filtro_pendencias)
        self.situacao_pendencias.currentIndexChanged.connect(self._atualizar_pendencias)
        self.busca_pendencias.textChanged.connect(self._atualizar_pendencias)
        self.descricao.textEdited.connect(self._editar_descricao)
        atalho_salvar = QShortcut(QKeySequence.StandardKey.Save, self)
        atalho_salvar.activated.connect(self._salvar)

    def _carregar_anos(self) -> None:
        ano_atual = date.today().year
        escolhido = self.ano.currentData() or ano_atual
        anos = {2025, 2026, ano_atual}
        anos.update(item.data.year for item in self.base.lancamentos)
        anos.update(item.data_baixa.year for item in self.base.lancamentos if item.data_baixa)
        anos.update(item.ano for item in self.base.pendencias)
        anos.update(item.vencimento.year for item in self.base.parcelas)
        anos.update(item.data_pagamento.year for item in self.base.pagamentos_fatura)
        anos.update(item.inicio.year for item in self.base.recorrencias)
        anos.add(max(anos) + 1)
        with QSignalBlocker(self.ano):
            self.ano.clear()
            for ano in sorted(anos):
                self.ano.addItem(str(ano), ano)
            indice = self.ano.findData(escolhido)
            self.ano.setCurrentIndex(indice if indice >= 0 else self.ano.findData(ano_atual))

    def _atualizar_listas(self, *_: object) -> None:
        self.grade.fechar_lixeira()
        ano = self.ano.currentData()
        mes = self.mes.currentIndex() + 1
        if self.abas.currentIndex() == self.indice_planejamento:
            self.planejamento.atualizar(self.base, ano, mes)
        tipo = self.tipo.currentData()
        inicio, fim = date(ano, mes, 1), date(ano, mes, monthrange(ano, mes)[1])
        dia_escolhido = self.dia.currentData() or 0
        if self.dia.count() != fim.day + 1:
            with QSignalBlocker(self.dia):
                self.dia.clear()
                self.dia.addItem("Todo o mês", 0)
                for dia in range(1, fim.day + 1):
                    self.dia.addItem(f"{dia:02d}", dia)
                self.dia.setCurrentIndex(dia_escolhido if dia_escolhido <= fim.day else 0)

        baixas = self.visao.currentIndex() == 1
        data_exibida = (lambda item: item.data_baixa) if baixas else (lambda item: item.data)
        if baixas:
            registros = self._baixas_no_periodo(inicio, fim)
        else:
            registros = fluxo.lancamentos_do_periodo(self.base, inicio, fim)
        dia = self.dia.currentData()
        situacao = self.situacao.currentText()
        self.visiveis = sorted([
            item for item in registros
            if (not tipo or item.tipo == tipo)
            and (not dia or data_exibida(item) == date(ano, mes, dia))
            and self._corresponde_situacao(item, situacao)
        ], key=lambda item: (data_exibida(item), item.aba, item.linha or 0, item.id))
        inicio_previsao = date(ano, mes, dia) if dia else inicio
        fim_previsao = inicio_previsao if dia else fim
        registros_historicos = [
            item for item in (*self.base.lancamentos, *lancamentos_cartao(self.base))
            if not item.cancelado
        ]
        historico = calcular_totais(registros_historicos)
        fim_anterior = inicio - timedelta(days=1)
        anteriores = calcular_totais(
            self._baixas_no_periodo(date.min, fim_anterior) if baixas
            else [item for item in registros_historicos if item.data < inicio]
        )
        self.saldo_anterior = anteriores.entradas_realizadas - anteriores.saidas_realizadas
        totais_periodo = calcular_totais([
            item for item in fluxo.lancamentos_do_periodo(self.base, inicio_previsao, fim_previsao)
            if not item.cancelado
        ])
        realizados = calcular_totais([
            item for item in registros
            if not item.cancelado and inicio_previsao <= item.data_baixa <= fim_previsao
        ]) if baixas else totais_periodo
        periodo_previsao = data_br(inicio_previsao) if dia else f"{MESES[mes - 1]}/{ano}"
        titulos_periodo = ("Receitas previstas", "Despesas previstas", "Saldo previsto",
                           "Receitas realizadas", "Despesas realizadas", "Saldo realizado")
        rotulos_periodo = self.rotulos_resumo[2:]
        for rotulo, titulo in zip(rotulos_periodo, titulos_periodo, strict=True):
            rotulo.setText(f"{titulo} · {periodo_previsao}")
        self.rotulos_resumo[0].setText(f"Saldo do mês anterior · {fim_anterior:%m/%Y}")
        self._colorir_saldo_anterior()
        self.valores_resumo[0].setToolTip("Receitas realizadas menos despesas realizadas acumuladas até o fim do mês anterior.")
        self.valores_resumo[1].setToolTip("Todas as receitas realizadas menos todas as despesas realizadas na base.")
        self.valores_resumo[4].setToolTip("Receitas previstas menos despesas previstas no período.")
        self.valores_resumo[7].setToolTip("Saldo anterior mais receitas realizadas menos despesas realizadas no período.")
        criterio = "pela data da baixa" if baixas else "por vencimento"
        self.titulo_grafico_inicio.setText(f"Entradas e saídas realizadas · {criterio}")
        self.titulo_liquido_inicio.setText(f"Movimento líquido · {criterio}")
        movimentos = [replace(item, data=data_exibida(item)) for item in self.visiveis]
        grupos_inicio = evolucao(movimentos, inicio, fim, "mensal")
        for grafico in (self.grafico_inicio, self.liquido_inicio):
            if grafico.grupos != grupos_inicio:
                grafico.grupos = grupos_inicio
                grafico.redesenhar()
        avisos = []
        if baixas:
            sem_data = sum(
                not item.cancelado and item.realizado_centavos is not None and item.data_baixa is None
                for item in self.base.lancamentos
            )
            if sem_data:
                avisos.append(f"{sem_data} baixas históricas sem data efetiva estão fora desta visão.")
        valores_anteriores = tuple(indicador.text() for indicador in self.valores_resumo)
        for indicador, valor in zip(self.valores_resumo, (
            self.saldo_anterior,
            historico.entradas_realizadas - historico.saidas_realizadas,
            totais_periodo.entradas_previstas, totais_periodo.saidas_previstas,
            totais_periodo.entradas_previstas - totais_periodo.saidas_previstas,
            realizados.entradas_realizadas, realizados.saidas_realizadas,
            self.saldo_anterior + realizados.entradas_realizadas - realizados.saidas_realizadas,
        ), strict=True):
            indicador.setText(moeda(valor))
        if (not self.reduzir_movimento and self.indicadores.isVisible()
                and valores_anteriores != tuple(indicador.text() for indicador in self.valores_resumo)):
            self.transicao.exibir(self.indicadores, inicio=0.85, duracao=170)
        self.resumo.setText(" ".join(avisos))
        self.resumo.setVisible(bool(avisos))
        nomes_cartoes = {cartao.id: cartao.nome for cartao in self.base.cartoes}
        with QSignalBlocker(self.grade):
            self.grade.clearContents()
            self.grade.setRowCount(len(self.visiveis))
            self.grade.setCurrentCell(-1, -1)
            for linha, item in enumerate(self.visiveis):
                situacao_item, _ = situacao_visual(item, date.today())
                preencher_linha(self.grade, linha, (
                    data_br(data_exibida(item)), item.tipo, self.rascunhos.get(item.id, item.descricao),
                    moeda(item.previsto_centavos), moeda(item.realizado_centavos), situacao_item, item.categoria,
                    nomes_cartoes.get(item.cartao_id, item.forma or "—"),
                ))
                if item.data_compra is not None:
                    self.grade.item(linha, 0).setToolTip(
                        f"Compra em {data_br(item.data_compra)} · vencimento em {data_br(item.data)}"
                    )
                    self.grade.item(linha, 2).setToolTip(
                        f"{item.descricao}\nCompra em {data_br(item.data_compra)}"
                    )
                for coluna in (3, 4):
                    self.grade.item(linha, coluna).setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
        self.grade.setVisible(bool(self.visiveis))
        self.sem_lancamentos.setVisible(not self.visiveis)
        periodo = f"{MESES[mes - 1]} de {ano}"
        if tipo:
            self.mensagem_vazia.setText(f"Nenhum lançamento no filtro selecionado em {periodo}.")
        else:
            destino = " Use Ano e Mês para consultar o histórico." if self.base.lancamentos else ""
            self.mensagem_vazia.setText(f"Nenhum lançamento em {periodo}.{destino}")
        self.ultimo_mes.setVisible(bool(self.base.lancamentos) and not tipo)
        self._selecionar_lancamento(-1)
        self._atualizar_pendencias()
        self._colorir_tipos()
        self._atualizar_aba(self.abas.currentIndex())
        self._mostrar_status()

    def _definir_movimento(self, reduzir: bool):
        self.reduzir_movimento = reduzir
        self.preferencias.setValue("aparencia/reduzir_movimento", reduzir)
        self.preferencias.sync()
        self.painel_dashboard.definir_movimento_reduzido(reduzir)
        self.retrato_paru.definir_movimento_reduzido(reduzir)
        for grafico in (self.grafico_inicio, self.liquido_inicio, self.planejamento.grafico):
            grafico.reduzir_movimento = reduzir
            if reduzir:
                grafico.redesenhar()
        if reduzir:
            self.transicao.finalizar()

    def _animar_aba(self, indice: int):
        if not self.reduzir_movimento and self.isVisible() and indice >= 0:
            if self.abas.widget(indice) is self.painel_dashboard:
                self.transicao.finalizar()
                self.painel_dashboard.animar_entrada()
            else:
                self.painel_dashboard.finalizar_transicao()
                self.transicao.exibir(self.abas.widget(indice))

    def _consultar_assistente(self):
        pergunta = self.pergunta_consulta.text().strip()
        if not pergunta or self.consulta_em_curso or self.transcrevendo_paru or self.gravacao_paru.fonte:
            return
        self.pausa_digitacao.stop()
        if self.voz_paru is not None:
            self.voz_paru.stop()
        atual = Consulta(self.ano.currentData(), self.mes.currentIndex() + 1)
        self.pergunta_consulta.clear()
        self.historico_consulta.appendPlainText(f"Você · {pergunta}\n")
        chave = chave_gemini()
        if chave:
            self.consulta_em_curso = (pergunta, atual)
            self.botao_consultar.setEnabled(False)
            self.botao_microfone.setEnabled(False)
            self.balao_paru.setText("Paru está escrevendo…")
            self.retrato_paru.reagir("escrevendo")
            if muda_so_periodo(pergunta, self.ultima_consulta):
                self._conversa_paru({"tipo": "consulta", "consulta": pergunta}, "")
                return
            self.gemini.conversar(chave, pergunta, {
                "hoje": date.today().isoformat(),
                "periodo_selecionado": contexto_gemini(atual),
                "ultima_consulta": contexto_gemini(self.ultima_consulta),
                "historico": self.contexto_paru[-8:],
            })
            return
        if pede_acao(pergunta):
            self._publicar_paru("Defina GEMINI_API_KEY no arquivo .env para registrar ou alterar lançamentos por aqui.")
            return
        self._mostrar_consulta(pergunta, atual)

    def _conversa_paru(self, dados, erro):
        if self.consulta_em_curso is None:
            return
        original, atual = self.consulta_em_curso
        if erro:
            if pede_acao(original):
                self._acao_paru(None, erro)
            else:
                self._resposta_modelo("", erro)
            return
        self.contexto_paru.append({"papel": "usuario", "texto": original})
        tipo = dados["tipo"]
        if tipo == "acao":
            self.contexto_paru[:] = self.contexto_paru[-8:]
            self._acao_paru(dados["acao"], "")
            return
        if tipo == "consulta":
            consulta = dados["consulta"]
            fatos, self.ultima_consulta = responder(
                self.base, consulta, atual, self.ultima_consulta, original=original,
            )
            contexto = contexto_gemini(self.ultima_consulta)
            self.contexto_paru.append({"papel": "recorte_consultado", "filtros": contexto})
            self.contexto_paru[:] = self.contexto_paru[-8:]
            self.gemini.redigir_consulta(chave_gemini(), original, fatos, contexto)
        else:
            resposta = dados["resposta"]
            self.contexto_paru.append({"papel": "paru", "texto": resposta[:600]})
            self.contexto_paru[:] = self.contexto_paru[-8:]
            self._redacao_paru(resposta)

    def _redacao_paru(self, resposta):
        if self.consulta_em_curso is None:
            return
        self.consulta_em_curso = None
        self.botao_consultar.setEnabled(True)
        self.botao_microfone.setEnabled(True)
        self._publicar_paru(resposta)

    def _acao_paru(self, dados, erro):
        if self.consulta_em_curso is None:
            return
        try:
            if erro:
                self._publicar_paru(erro)
                return
            try:
                proposta = preparar(self.base, dados, date.today(), f"paru-{uuid4().hex}")
            except ValueError as erro:
                self._publicar_paru(str(erro))
                return
            mensagem = QMessageBox(QMessageBox.Icon.Question, "Confirmar operação",
                                   proposta.resumo, parent=self)
            mensagem.setTextFormat(Qt.TextFormat.PlainText)
            salvar = mensagem.addButton("Confirmar", QMessageBox.ButtonRole.AcceptRole)
            mensagem.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
            mensagem.exec()
            if mensagem.clickedButton() != salvar:
                self._publicar_paru("Operação cancelada.")
                return
            try:
                nova = proposta.aplicar(self.base)
            except ValueError as erro:
                self._publicar_paru(str(erro))
                return
            if not self._gravar_base(nova):
                self._publicar_paru("A operação não foi gravada. Confira a mensagem de erro e tente novamente.")
                return
            rotulo = {"receita": "Receita registrada.", "despesa": "Despesa registrada.",
                      "editar": "Alteração salva.", "baixa": "Baixa registrada."}[proposta.operacao]
            gesto = proposta.operacao if proposta.operacao in {"receita", "despesa"} else "resposta"
            self._publicar_paru(f"{rotulo}\n{proposta.resumo}", gesto)
        finally:
            self.consulta_em_curso = None
            self.botao_consultar.setEnabled(True)
            self.botao_microfone.setEnabled(True)

    def _digitando_para_paru(self, texto):
        falando = self.voz_paru is not None and self.voz_paru.state() == QTextToSpeech.State.Speaking
        if texto.strip() and not self.consulta_em_curso and not falando:
            self.retrato_paru.reagir("digitando")
            self.pausa_digitacao.start(900)

    def _microfone_paru(self):
        if self.gravacao_paru.fonte is not None:
            self._encerrar_gravacao_paru()
            return
        if not chave_gemini():
            self.balao_paru.setText("O áudio precisa da chave GEMINI_API_KEY no arquivo .env.")
            return
        self.pausa_digitacao.stop()
        if self.voz_paru is not None:
            self.voz_paru.stop()
        try:
            self.gravacao_paru.iniciar()
        except ValueError as erro:
            self.balao_paru.setText(str(erro))
            return
        self.pergunta_consulta.setReadOnly(True)
        self.botao_consultar.setEnabled(False)
        self.botao_ouvir_paru.setEnabled(False)
        self.botao_microfone.setText("Encerrar gravação")
        self.balao_paru.setText("Estou ouvindo…")
        self.retrato_paru.reagir("ouvindo")

    def _encerrar_gravacao_paru(self):
        wav = self.gravacao_paru.encerrar()
        chave = chave_gemini()
        if not wav or not chave:
            self._transcricao_paru("", "Não consegui transcrever. Confira o microfone e a chave Gemini.")
            return
        self.transcrevendo_paru = True
        self.botao_microfone.setEnabled(False)
        self.balao_paru.setText("Estou transcrevendo o áudio…")
        self.retrato_paru.reagir("escrevendo")
        self.gemini.transcrever(chave, wav)

    def _transcricao_paru(self, texto, aviso):
        self.transcrevendo_paru = False
        self.botao_microfone.setEnabled(True)
        self.botao_microfone.setText("Gravar áudio")
        self.botao_consultar.setEnabled(True)
        self.botao_ouvir_paru.setEnabled(bool(self.ultima_fala_paru))
        self.pergunta_consulta.setReadOnly(False)
        self.retrato_paru.reagir("repouso")
        if texto:
            self.enviar_com_voz = True
            self.pergunta_consulta.setText(texto)
            self.pergunta_consulta.setFocus()
        self.balao_paru.setText(aviso or "Revise a transcrição e envie quando estiver pronto.")

    def _ouvir_paru(self):
        if not self.ultima_fala_paru:
            return
        if self.voz_paru is None:
            self.voz_paru = QTextToSpeech(self)
            portugues = QLocale(QLocale.Language.Portuguese, QLocale.Territory.Brazil)
            if portugues in self.voz_paru.availableLocales():
                self.voz_paru.setLocale(portugues)
            self.voz_paru.stateChanged.connect(self._estado_voz_paru)
        if self.voz_paru.state() == QTextToSpeech.State.Speaking:
            self.voz_paru.stop()
        elif self.voz_paru.state() == QTextToSpeech.State.Error:
            self.balao_paru.setText("A voz do Windows está indisponível. A resposta continua no histórico.")
        else:
            self.voz_paru.say(self.ultima_fala_paru)

    def _estado_voz_paru(self, estado):
        falando = estado == QTextToSpeech.State.Speaking
        self.botao_ouvir_paru.setText("Parar áudio" if falando else "Ouvir última resposta")
        self.retrato_paru.reagir("falando" if falando else "repouso")
        if estado == QTextToSpeech.State.Error:
            self.balao_paru.setText("A voz do Windows está indisponível. A resposta continua no histórico.")

    def _mostrar_consulta(self, pergunta, atual, *, original=""):
        resposta, self.ultima_consulta = responder(self.base, pergunta, atual, self.ultima_consulta, original=original)
        self._publicar_paru(resposta)

    def _publicar_paru(self, resposta, gesto="resposta"):
        self.historico_consulta.appendPlainText(f"Paru · {resposta}\n")
        resumo = " ".join(resposta.split())
        self.balao_paru.setText(resumo if len(resumo) <= 180 else resumo[:177].rsplit(" ", 1)[0] + "…")
        self.ultima_fala_paru = resposta
        self.botao_ouvir_paru.setEnabled(True)
        self.retrato_paru.reagir(gesto)
        falar, self.enviar_com_voz = self.enviar_com_voz, False
        if falar and self.aba_paru.isVisible():
            self._ouvir_paru()

    def _resposta_modelo(self, interpretada, aviso):
        if self.consulta_em_curso is None:
            return
        original, atual = self.consulta_em_curso
        self.consulta_em_curso = None
        self.botao_consultar.setEnabled(True)
        self.botao_microfone.setEnabled(True)
        if aviso or interpretada:
            self.historico_consulta.appendPlainText(aviso or f"Consulta interpretada · {interpretada}")
        self._mostrar_consulta(interpretada or original, atual, original=original)

    def _atualizar_aba(self, indice: int) -> None:
        self.grade.fechar_lixeira()
        if self.abas.widget(indice) is not self.aba_paru:
            if self.gravacao_paru.fonte is not None:
                self.gravacao_paru.cancelar()
                self._transcricao_paru("", "Gravação cancelada.")
            if self.voz_paru is not None:
                self.voz_paru.stop()
        for filtro in (self.dia, self.situacao, self.visao):
            filtro.setEnabled(indice == 0)
        self.tipo.setEnabled(indice in (0, 3))
        usa_periodo_principal = indice in (0, 3, 4, self.indice_planejamento) or (
            indice == 1 and self.periodo_pendencias.currentData() == "mes"
        )
        self.ano.setEnabled(usa_periodo_principal)
        self.mes.setEnabled(usa_periodo_principal)
        if indice == 2:
            self.painel_cartoes.atualizar(self.base)
        if indice == 3:
            self.painel_dashboard.atualizar(self.base, self.ano.currentData(), self.mes.currentIndex() + 1, self.tipo.currentData())
        if indice == self.indice_investimentos:
            self._atualizar_investimentos()
        if indice == self.indice_planejamento:
            self.planejamento.atualizar(self.base, self.ano.currentData(), self.mes.currentIndex() + 1)
        self._mostrar_status()

    def _alterar_filtro_pendencias(self, *_: int) -> None:
        self._atualizar_pendencias()
        if self.abas.currentIndex() == 1:
            self._atualizar_aba(1)

    def _atualizar_pendencias(self, *_: object) -> None:
        selecionada = self._pendencia_selecionada()
        ano, mes = self.ano.currentData(), self.mes.currentIndex() + 1
        indice_mensal = self.periodo_pendencias.findData("mes")
        self.periodo_pendencias.setItemText(indice_mensal, f"Mês selecionado ({MESES[mes - 1]} de {ano})")
        periodo = self.periodo_pendencias.currentData()
        if periodo == "mes":
            no_periodo = filtrar_pendencias(self.base.pendencias, ano=ano, mes=mes)
        elif isinstance(periodo, int):
            no_periodo = filtrar_pendencias(self.base.pendencias, ano=periodo)
        else:
            no_periodo = self.base.pendencias
        decisao = self.situacao_pendencias.currentData()
        self.pendencias_visiveis = filtrar_pendencias(
            no_periodo,
            decisao=None if decisao == "todas" else decisao,
            busca=self.busca_pendencias.text(),
        )
        em_revisao = sum(not item.decisao for item in self.base.pendencias)
        importadas = sum(item.decisao == "Importada" for item in self.base.pendencias)
        descartadas = sum(item.decisao == "Descartada" for item in self.base.pendencias)
        self.contagem_pendencias.setText(
            f"{len(self.pendencias_visiveis)} de {len(no_periodo)} linhas no período"
            f"   ·   Histórico completo — {em_revisao} aguardando, {importadas} importadas e {descartadas} descartadas"
        )
        self.abas.setTabText(1, f"Pendências ({em_revisao})")
        linha_selecionada = -1
        with QSignalBlocker(self.grade_pendencias):
            self.grade_pendencias.clearContents()
            self.grade_pendencias.setRowCount(len(self.pendencias_visiveis))
            for linha, item in enumerate(self.pendencias_visiveis):
                preencher_linha(self.grade_pendencias, linha, (
                    f"{item.aba} · linha {item.linha}", data_br(item.data), item.descricao,
                    item.motivos, item.decisao or "Aguardando revisão",
                ))
                if selecionada and selecionada.id == item.id:
                    linha_selecionada = linha
            self.grade_pendencias.setCurrentCell(linha_selecionada, 0 if linha_selecionada >= 0 else -1)
        tem_resultados = bool(self.pendencias_visiveis)
        self.grade_pendencias.setVisible(tem_resultados)
        self.sem_pendencias.setVisible(not tem_resultados)
        self.detalhe_pendencia.setVisible(tem_resultados)
        self._selecionar_pendencia(linha_selecionada)

    def _baixas_no_periodo(self, inicio: date, fim: date) -> list[Lancamento]:
        diretas = [
            item for item in self.base.lancamentos if item.data_baixa and inicio <= item.data_baixa <= fim
            and item.realizado_centavos is not None and not item.cancelado
        ]
        cartoes = {cartao.id: cartao.nome for cartao in self.base.cartoes}
        for pagamento in self.base.pagamentos_fatura:
            data = pagamento.data_pagamento
            if inicio <= data <= fim:
                total = pagamento.principal_centavos + pagamento.juros_centavos + pagamento.multa_centavos - pagamento.desconto_centavos
                diretas.append(Lancamento(
                    id=f"pagamento-{pagamento.id}", tipo="Despesa", descricao=f"Fatura · {cartoes[pagamento.cartao_id]}",
                    data=pagamento.vencimento, previsto_centavos=None, realizado_centavos=total, status="Realizado",
                    data_baixa=data, forma="Cartão", motivo=pagamento.motivo, juros_centavos=pagamento.juros_centavos,
                ))
        return diretas

    @staticmethod
    def _corresponde_situacao(item: Lancamento, situacao: str) -> bool:
        if situacao == "Todas":
            return True
        if item.cancelado:
            return False
        if situacao == "Baixas sem data":
            return item.realizado_centavos is not None and item.data_baixa is None and item.forma != "Cartão"
        tipo = "Receita" if situacao in {"Recebido", "A receber"} else "Despesa"
        if item.tipo != tipo:
            return False
        if situacao in {"Pago", "Recebido"}:
            return item.realizado_centavos is not None and (not item.renegociado_centavos or item.realizado_centavos > 0)
        if item.forma == "Cartão":
            return (item.previsto_liquido_centavos or 0) > (item.realizado_centavos or 0)
        return item.realizado_centavos is None

    def _abrir_ultimo_mes(self) -> None:
        ultimo = max(item.data for item in self.base.lancamentos)
        with QSignalBlocker(self.ano), QSignalBlocker(self.mes):
            self.ano.setCurrentIndex(self.ano.findData(ultimo.year))
            self.mes.setCurrentIndex(ultimo.month - 1)
        self._atualizar_listas()
        self.grade.setFocus()

    def _selecionar_lancamento(self, linha: int, *_: int) -> None:
        item = self.visiveis[linha] if 0 <= linha < len(self.visiveis) else None
        direto = item is not None and item.forma != "Cartão"
        pertence_base = direto and any(registro.id == item.id for registro in self.base.lancamentos)
        self.descricao.setEnabled(pertence_base)
        self.editar.setEnabled(pertence_base and not item.recorrencia_id)
        self.mudar_forma.setEnabled(pertence_base)
        fatura_em_aberto = bool(item and item.forma == "Cartão" and item.cartao_id
                                and (item.previsto_liquido_centavos or 0) > (item.realizado_centavos or 0))
        self.ver_acordo.setEnabled(bool(item and (item.renegociado_centavos or item.origem.startswith("acordo:"))))
        self.baixar.setEnabled(bool(direto and item.data_baixa is None) or fatura_em_aberto)
        self.baixar.setText("Dar baixa na fatura" if fatura_em_aberto else "Dar baixa")
        self.estornar.setEnabled(bool(direto and item.tipo == "Despesa" and item.data_baixa and (item.realizado_centavos or 0) > 0))
        self.cancelar_baixa.setEnabled(bool(
            pertence_base and item.realizado_centavos is not None and not item.cancelado
        ))
        self.acao_alterar_recorrencia.setEnabled(bool(item and item.recorrencia_id))
        self.acao_encerrar_recorrencia.setEnabled(bool(item and item.recorrencia_id))
        self.descricao.setText(self.rascunhos.get(item.id, item.descricao) if item else "")

    def _selecionar_pendencia(self, linha: int, *_: int) -> None:
        item = self.pendencias_visiveis[linha] if 0 <= linha < len(self.pendencias_visiveis) else None
        editavel = item is not None and not item.decisao
        self.revisar.setEnabled(editavel)
        self.ignorar.setEnabled(editavel)
        if item is None:
            self.detalhe_pendencia.clear()
            return
        fonte = f"{item.origem} · " if item.origem else ""
        motivo = f"{item.decisao or 'Aguardando revisão'} · {fonte}{item.aba}, linha {item.linha}\n{item.motivos}"
        dados = dados_da_pendencia(item.dados_originais)
        self.detalhe_pendencia.setPlainText(f"{motivo}\n\nDados da planilha de origem\n{dados}" if dados else motivo)

    def _editar_descricao(self, descricao: str) -> None:
        linha = self.grade.currentRow()
        if not 0 <= linha < len(self.visiveis):
            return
        item = self.visiveis[linha]
        if descricao == item.descricao:
            self.rascunhos.pop(item.id, None)
        else:
            self.rascunhos[item.id] = descricao
        celula = self.grade.item(linha, 2)
        celula.setText(descricao)
        celula.setToolTip(descricao)
        self._mostrar_status()

    def _lancamento_selecionado(self) -> Lancamento | None:
        linha = self.grade.currentRow()
        return self.visiveis[linha] if 0 <= linha < len(self.visiveis) else None

    def _menu_lancamento(self, posicao) -> None:
        celula = self.grade.indexAt(posicao)
        if not celula.isValid():
            return
        self.grade.setCurrentCell(celula.row(), celula.column())
        item = self._lancamento_selecionado()
        if item is None:
            return

        menu = QMenu(self.grade)
        for acao in (self.editar, self.mudar_forma, self.baixar, self.cancelar_baixa,
                     self.estornar, self.ver_acordo, self.acao_alterar_recorrencia,
                     self.acao_encerrar_recorrencia):
            if acao.isEnabled():
                menu.addAction(acao)

        cartao = item.forma == "Cartão" and bool(item.cartao_id)
        if cartao:
            menu.addAction("Ver fatura e pagamentos", lambda: self._abrir_faturas(item=item))
        hoje = date.today()
        if ((cartao and self.baixar.isEnabled() and item.data <= hoje and not item.cancelado)
                or any(origem.id == item.id for origem, _ in origens_historicas(self.base, hoje))):
            menu.addAction("Renegociar dívida", lambda: abrir_acordo(self))
        if fluxo.pode_excluir_lancamento(self.base, item):
            if not menu.isEmpty():
                menu.addSeparator()
            menu.addAction("Excluir lançamento", lambda: self._excluir_lancamento(item))
        if not menu.isEmpty():
            menu.exec(self.grade.viewport().mapToGlobal(posicao))
        menu.deleteLater()

    def _pode_excluir_linha(self, linha: int) -> bool:
        return 0 <= linha < len(self.visiveis) and fluxo.pode_excluir_lancamento(self.base, self.visiveis[linha])

    def _excluir_linha(self, linha: int) -> None:
        if self._pode_excluir_linha(linha):
            self._excluir_lancamento(self.visiveis[linha])

    def _excluir_lancamento(self, item: Lancamento) -> None:
        aviso = f'Excluir o lançamento “{item.descricao}”?'
        if item.realizado_centavos is not None:
            aviso += "\n\nA baixa deste lançamento também será removida dos saldos."
        if QMessageBox.question(self, "Excluir lançamento", aviso,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        if not fluxo.pode_excluir_lancamento(self.base, item):
            return
        base = replace(self.base, lancamentos=[registro for registro in self.base.lancamentos if registro.id != item.id])
        if self._gravar_base(base):
            self.rascunhos.pop(item.id, None)
            self._mostrar_status("Lançamento excluído · XLSX salvo")

    def _mudar_forma_pagamento(self):
        item = self._lancamento_selecionado()
        if item is None or not self.mudar_forma.isEnabled():
            return
        form = Formulario(self, "Forma de pagamento")
        form.aviso(item.descricao)
        opcoes = FORMAS_DIRETAS if item.tipo == "Despesa" else tuple(
            opcao for opcao in FORMAS_DIRETAS if opcao[1] != "Cartão de crédito"
        )
        forma = form.escolha("Forma de pagamento", opcoes, item.forma)
        cartao = self._seletor_cartao(form, item.cartao_id)

        def exibir_cartao():
            form.layout.setRowVisible(cartao, forma.currentData() == "Cartão de crédito")

        forma.currentIndexChanged.connect(exibir_cartao)
        exibir_cartao()
        form.aviso("O vínculo mantém a data e os valores do lançamento original. Para gerar parcelas, cadastre uma nova compra no crédito.")

        def salvar():
            cartao_id = self._validar_vinculo_cartao(forma.currentData(), cartao)
            return self._gravar_base(replace(self.base, lancamentos=[
                replace(registro, forma=forma.currentData(), cartao_id=cartao_id)
                if registro.id == item.id else registro for registro in self.base.lancamentos
            ]))

        form.executar(salvar)

    def _seletor_cartao(self, form, escolhido="", *, opcional=False):
        opcoes = (("Sem cartão vinculado" if opcional else "Selecione", ""),
                  *((cartao.nome, cartao.id) for cartao in self.base.cartoes))
        return form.escolha("Cartão", opcoes, escolhido)

    def _validar_vinculo_cartao(self, forma, seletor):
        if forma != "Cartão de crédito":
            return ""
        cartao_id = seletor.currentData()
        if not any(cartao.id == cartao_id for cartao in self.base.cartoes):
            raise ValueError("Selecione um cartão cadastrado na aba Cartões.")
        return cartao_id

    def _editar_selecionado(self):
        if self.editar.isEnabled():
            self._formulario_lancamento(self._lancamento_selecionado())

    def _editar_lancamento_clicado(self, linha: int, coluna: int) -> None:
        self.grade.setCurrentCell(linha, coluna)
        self._editar_selecionado()

    def _data_sugerida(self) -> date:
        ano, mes = self.ano.currentData(), self.mes.currentIndex() + 1
        hoje = date.today()
        return date(ano, mes, self.dia.currentData() or (hoje.day if (ano, mes) == (hoje.year, hoje.month) else 1))

    def _abrir_faturas(self, *, item: Lancamento | None = None):
        dialogo = QDialog(self)
        dialogo.setWindowTitle("Faturas e pagamentos")
        dialogo.resize(1050, 650)
        layout = QVBoxLayout(dialogo)
        painel = PainelFaturas(self._gravar_base, horizonte=item.data if item else None)
        painel.atualizar(self.base)
        layout.addWidget(painel)
        if item is not None:
            if not painel.selecionar_fatura(item.cartao_id, item.data):
                QMessageBox.warning(self, "Fatura", "Não foi possível localizar a fatura desta cobrança.")
                return
            dialogo.setWindowTitle("Fatura da cobrança selecionada")
        dialogo.exec()

    def _formulario_lancamento(self, item: Lancamento | None = None):
        form = Formulario(self, "Editar lançamento" if item else "Novo lançamento")
        tipo = form.escolha("Tipo", TIPOS, item.tipo if item else "Despesa")
        descricao = form.texto("Descrição", self.rascunhos.get(item.id, item.descricao) if item else "")
        vencimento = form.data("Vencimento", item.data if item else self._data_sugerida())
        linha_data_compra = form.layout.rowCount()
        informar_compra, data_compra = form.data_opcional("Data da compra", item.data_compra if item else None, self._data_sugerida())
        valor = form.texto("Valor previsto (R$)", valor_editavel(item.previsto_centavos) if item else "")
        essencial = form.escolha("Essencialidade da despesa", ESSENCIALIDADE, item.essencial if item else None)
        categoria, valor_categoria = seletor_categoria(
            essencial, tipo=tipo, atual=item.categoria if item else "", classe_original=item.essencial if item else None,
        )
        form.layout.addRow("Categoria", categoria)
        tags = form.texto("Tags separadas por vírgula", item.tags if item else "")
        forma = form.escolha("Forma de pagamento", FORMAS_DIRETAS, item.forma if item else "")
        conta = form.escolha("Conta", (("Sem conta vinculada", ""),)
                            + tuple((c.nome, c.id) for c in self.base.contas), item.conta_id if item else "")
        cartao = self._seletor_cartao(form, item.cartao_id if item else "", opcional=item is not None)
        compra_em = form.data("Data da compra no cartão", date.today())
        parcelas = form.numero("Quantidade de parcelas", 1, 1, 999)
        parcela = form.texto("Valor de cada parcela (R$)")
        previa = QLabel()
        previa.setWordWrap(True)
        form.layout.addRow(previa)

        def usa_cartao():
            return tipo.currentData() == "Despesa" and forma.currentData() == "Cartão de crédito"

        def atualizar_cartao(*_):
            visivel = item is None and usa_cartao()
            form.layout.setRowVisible(cartao, tipo.currentData() == "Despesa" if item else usa_cartao())
            if item and not usa_cartao() and cartao.currentData():
                with QSignalBlocker(cartao):
                    cartao.setCurrentIndex(0)
            for controle in (compra_em, parcelas, parcela, previa):
                form.layout.setRowVisible(controle, visivel)
            for controle in (vencimento, valor, linha_data_compra):
                form.layout.setRowVisible(controle, not visivel)
            form.layout.setRowVisible(conta, not usa_cartao() and bool(self.base.contas))
            selecionado = next((c for c in self.base.cartoes if c.id == cartao.currentData()), None)
            if selecionado:
                data = compra_em.date().toPython()
                primeira = primeiro_vencimento(cartao_na_data(self.base, selecionado, data), data)
                previa.setText(f"Primeira parcela em {data_br(primeira)}")
            else:
                previa.setText("Cadastre um cartão na aba Cartões." if not self.base.cartoes else "Selecione um cartão.")

        tipo.currentIndexChanged.connect(atualizar_cartao)
        forma.currentIndexChanged.connect(atualizar_cartao)
        def escolher_cartao():
            if item and tipo.currentData() == "Despesa":
                if cartao.currentData():
                    forma.setCurrentIndex(forma.findData("Cartão de crédito"))
                elif usa_cartao():
                    forma.setCurrentIndex(forma.findData(""))
            atualizar_cartao()

        cartao.currentIndexChanged.connect(escolher_cartao)
        compra_em.dateChanged.connect(atualizar_cartao)
        atualizar_cartao()

        def salvar():
            base = deepcopy(self.base)
            if forma.currentData() == "Cartão de crédito" and tipo.currentData() != "Despesa":
                raise ValueError("A forma cartão de crédito está disponível para despesas.")
            cartao_id = self._validar_vinculo_cartao(forma.currentData(), cartao)
            if item is None and usa_cartao():
                data = compra_em.date().toPython()
                nova = registrar_compra(
                    base, cartao_id=cartao_id, descricao=descricao.text(), data_compra=data,
                    valor_centavos=centavos(parcela.text()) * parcelas.value(), quantidade_parcelas=parcelas.value(),
                    categoria=valor_categoria(), essencial=essencial.currentData(), tags=tags.text(),
                )
                if not self._gravar_base(nova):
                    return False
                self._ir_para_data(nova.parcelas[-parcelas.value()].vencimento)
                return True
            campos = {
                "tipo": tipo.currentData(), "descricao": descricao.text(), "data": vencimento.date().toPython(),
                "categoria": valor_categoria(), "essencial": essencial.currentData() if tipo.currentData() == "Despesa" else None,
                "tags": tags.text(), "forma": forma.currentData(),
                "conta_id": "" if usa_cartao() else conta.currentData(),
                "data_compra": data_compra.date().toPython() if informar_compra.isChecked() else None,
            }
            if item:
                campos["cartao_id"] = cartao_id
                if item.origem and item.essencial is None and campos["essencial"] is None:
                    del campos["essencial"]
                fluxo.editar_lancamento(base, item.id, previsto_centavos=centavos(valor.text()) if valor.text().strip() else None, **campos)
            else:
                fluxo.adicionar_lancamento(base, valor_centavos=centavos(valor.text()), **campos)
            if not self._gravar_base(base):
                return False
            if item:
                self.rascunhos.pop(item.id, None)
            self._ir_para_data(campos["data"])
            return True

        form.executar(salvar)

    def _formulario_baixa(self, estorno: bool = False):
        item = self._lancamento_selecionado()
        if item is None:
            return
        if not estorno and item.forma == "Cartão":
            self._abrir_faturas(item=item)
            return
        form = Formulario(self, "Estornar despesa" if estorno else "Registrar baixa")
        form.aviso(item.descricao)
        legado = item.realizado_centavos is not None and not item.data_baixa
        if legado:
            form.aviso("Confira a data em que esta baixa histórica realmente aconteceu.")
        data_efetiva = form.data("Data efetiva", item.data if legado else date.today())
        padrao = item.realizado_centavos if item.realizado_centavos is not None else item.previsto_liquido_centavos
        valor = form.texto("Valor efetivo (R$)", valor_editavel(padrao))
        motivo = form.texto("Motivo" if estorno else "Motivo da diferença")
        acordo = next((p for p in self.base.parcelas_acordo if p.id == item.id), None) if not estorno else None
        juros = form.texto("Dos quais juros (R$)", "0,00") if not estorno and item.tipo == "Despesa" else None
        if acordo and juros is not None:
            juros.setReadOnly(True)
            form.aviso("Os juros desta baixa são calculados pela proporção definida no acordo.")

            def atualizar_juros():
                try:
                    efetivo = centavos(valor.text())
                except ValueError:
                    juros.clear()
                    return
                juros.setText(valor_editavel(fluxo.juros_da_parcela(acordo, max(0, efetivo))))

            valor.textChanged.connect(atualizar_juros)
            atualizar_juros()

        def salvar():
            base = deepcopy(self.base)
            data = data_efetiva.date().toPython()
            efetivo = centavos(valor.text())
            if estorno:
                fluxo.registrar_estorno(base, item.id, data, efetivo, motivo.text())
            else:
                fluxo.registrar_baixa(base, item.id, data, efetivo, motivo.text(), centavos(juros.text()) if juros else 0)
            return self._gravar_base(base)

        form.executar(salvar)

    def _cancelar_baixa_selecionada(self):
        item = self._lancamento_selecionado()
        if item is None or not self.cancelar_baixa.isEnabled():
            return
        quando = f" em {data_br(item.data_baixa)}" if item.data_baixa else " registrada sem data efetiva"
        escolha = QMessageBox.question(
            self, "Cancelar baixa",
            f"Cancelar a baixa de {moeda(item.realizado_centavos)}{quando}?\n\n"
            f"{item.descricao}\nO lançamento voltará a ficar em aberto.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if escolha != QMessageBox.StandardButton.Yes:
            return
        base = deepcopy(self.base)
        try:
            fluxo.cancelar_baixa(base, item.id)
        except ValueError as erro:
            QMessageBox.warning(self, "Cancelar baixa", str(erro))
            return
        self._gravar_base(base)

    def _configurar_abertura(self):
        abertura = self.base.abertura
        form = Formulario(self, "Saldo inicial")
        form.aviso("Informe o valor imediatamente anterior aos movimentos do dia de referência, que serão somados ao saldo.")
        data = form.data("Data de referência", abertura.data if abertura else self._data_sugerida())
        valor = form.texto("Saldo inicial (R$)", valor_editavel(abertura.saldo_centavos if abertura else None))
        form.executar(lambda: self._gravar_base(replace(
            self.base, abertura=Abertura(data.date().toPython(), centavos(valor.text())),
        )))

    def _consultar_inicializacao(self):
        try:
            self.inicializacao.setChecked(atalho_inicializacao().is_file())
            self.inicializacao.setEnabled(getattr(sys, "frozen", False))
        except OSError:
            self.inicializacao.setEnabled(False)

    def _alternar_inicializacao(self, ativar: bool):
        try:
            configurar_inicializacao(atalho_inicializacao(), self.repositorio.caminho, ativar)
        except OSError as erro:
            QMessageBox.warning(self, "Inicialização no Windows", str(erro))
        self._consultar_inicializacao()

    def _nova_recorrencia(self):
        form = Formulario(self, "Nova recorrência mensal")
        tipo = form.escolha("Tipo", TIPOS, "Despesa")
        descricao = form.texto("Descrição")
        inicio = form.data("Início da vigência", self._data_sugerida())
        dia = form.numero("Dia de vencimento", self._data_sugerida().day, 1, 31)
        valor = form.texto("Valor previsto (R$)")
        essencial = form.escolha("Essencialidade da despesa", ESSENCIALIDADE)
        categoria, valor_categoria = seletor_categoria(essencial, tipo=tipo)
        form.layout.addRow("Categoria", categoria)
        tags = form.texto("Tags separadas por vírgula")
        forma = form.escolha("Forma de pagamento", FORMAS_DIRETAS)
        cartao = self._seletor_cartao(form)
        previa = QLabel()
        previa.setWordWrap(True)
        form.layout.addRow(previa)

        def atualizar_cartao():
            credito = tipo.currentData() == "Despesa" and forma.currentData() == "Cartão de crédito"
            form.layout.setRowVisible(cartao, credito)
            form.layout.setRowVisible(previa, credito)
            rotulo = form.layout.labelForField(dia)
            rotulo.setText("Dia da cobrança mensal" if credito else "Dia de vencimento")
            previa.setText(
                "O vencimento segue o fechamento do cartão. A assinatura continua até você encerrar a recorrência."
                if self.base.cartoes else "Cadastre um cartão na aba Cartões."
            )

        forma.currentIndexChanged.connect(atualizar_cartao)
        tipo.currentIndexChanged.connect(atualizar_cartao)
        atualizar_cartao()

        def salvar():
            if tipo.currentData() != "Despesa" and forma.currentData() == "Cartão de crédito":
                raise ValueError("A forma cartão de crédito está disponível para despesas.")
            cartao_id = self._validar_vinculo_cartao(forma.currentData(), cartao)
            base = deepcopy(self.base)
            regra = fluxo.adicionar_recorrencia(base, fluxo.Recorrencia(
                id=uuid4().hex, tipo=tipo.currentData(), descricao=descricao.text(), inicio=inicio.date().toPython(),
                dia=dia.value(), valor_centavos=centavos(valor.text()), categoria=valor_categoria(),
                essencial=essencial.currentData() if tipo.currentData() == "Despesa" else None, tags=tags.text(), forma=forma.currentData(),
                cartao_id=cartao_id,
            ))
            if not self._gravar_base(base):
                return False
            destino = regra.inicio
            if cartao_id:
                cobranca = fluxo._vencimento(regra, destino.year, destino.month)
                if cobranca is None:
                    ano, mes = (destino.year + 1, 1) if destino.month == 12 else (destino.year, destino.month + 1)
                    cobranca = fluxo._vencimento(regra, ano, mes)
                escolhido = next(item for item in base.cartoes if item.id == cartao_id)
                destino = primeiro_vencimento(cartao_na_data(base, escolhido, cobranca), cobranca)
            self._ir_para_data(destino)
            return True

        form.executar(salvar)

    def _alterar_recorrencia(self):
        item = self._lancamento_selecionado()
        if not item or not item.recorrencia_id:
            return
        form = Formulario(self, "Ajustar previsão recorrente")
        form.aviso(item.descricao)
        valor = form.texto("Novo valor previsto (R$)", valor_editavel(item.previsto_centavos))
        assinatura = item.forma == "Cartão" and item.data_compra is not None
        opcoes = (("Nesta e nas seguintes", True),) if assinatura else (
            ("Só nesta ocorrência", False), ("Nesta e nas seguintes", True),
        )
        vigencia = form.escolha("Aplicar em", opcoes)
        referencia = item.data_compra if assinatura else item.data

        def salvar():
            base = deepcopy(self.base)
            fluxo.alterar_recorrencia(base, item.recorrencia_id, referencia.year, referencia.month,
                                     centavos(valor.text()), seguintes=vigencia.currentData())
            return self._gravar_base(base)

        form.executar(salvar)

    def _cancelar_recorrencia(self):
        item = self._lancamento_selecionado()
        if not item or not item.recorrencia_id:
            return
        ano, mes = self.ano.currentData(), self.mes.currentIndex() + 1
        if item.forma == "Cartão" and item.data_compra:
            ano, mes = item.data_compra.year, item.data_compra.month
        if QMessageBox.question(
            self, "Encerrar recorrência", f"Encerrar {item.descricao} a partir de {MESES[mes-1]} de {ano}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        base = deepcopy(self.base)
        try:
            fluxo.cancelar_recorrencia(base, item.recorrencia_id, ano, mes)
            self._gravar_base(base)
        except ValueError as erro:
            QMessageBox.warning(self, "Encerrar recorrência", str(erro))

    def _ir_para_data(self, data: date):
        with QSignalBlocker(self.ano), QSignalBlocker(self.mes), QSignalBlocker(self.dia), QSignalBlocker(self.visao):
            indice = self.ano.findData(data.year)
            if indice < 0:
                self.ano.addItem(str(data.year), data.year)
                indice = self.ano.count() - 1
            self.ano.setCurrentIndex(indice)
            self.mes.setCurrentIndex(data.month - 1)
            self.dia.setCurrentIndex(0)
            self.visao.setCurrentIndex(0)
        self._atualizar_listas()

    def _gravar_base(self, base: Base) -> bool:
        try:
            self.repositorio.salvar(base)
        except Exception as erro:
            QMessageBox.warning(self, "Falha ao salvar o XLSX", str(erro))
            return False
        self.base = base
        self._carregar_anos()
        self._atualizar_listas()
        self._mostrar_status("XLSX salvo")
        return True

    def _atualizar_investimentos(self):
        self.investimentos_visiveis = sorted(self.base.investimentos, key=lambda item: item.data, reverse=True)
        aportes = sum(item.valor_centavos for item in self.investimentos_visiveis if item.tipo == "Aporte")
        resgates = sum(item.valor_centavos for item in self.investimentos_visiveis if item.tipo == "Resgate")
        self.resumo_investimentos.setText(
            f"Aportes {moeda(aportes)} · Resgates {moeda(resgates)} · Aportes líquidos {moeda(aportes - resgates)}"
        )
        self.grade_investimentos.setRowCount(len(self.investimentos_visiveis))
        for linha, item in enumerate(self.investimentos_visiveis):
            for coluna, valor in enumerate((data_br(item.data), item.tipo, item.descricao, moeda(item.valor_centavos))):
                self.grade_investimentos.setItem(linha, coluna, QTableWidgetItem(valor))

    def _formulario_investimento(self, item=None):
        form = Formulario(self, "Editar investimento" if item else "Novo aporte ou resgate")
        tipo = form.escolha("Movimento", (("Aporte", "Aporte"), ("Resgate", "Resgate")), item.tipo if item else "Aporte")
        data = form.data("Data efetiva", item.data if item else date.today())
        descricao = form.texto("Descrição", item.descricao if item else "")
        valor = form.texto("Valor (R$)", valor_editavel(item.valor_centavos) if item else "")

        def salvar():
            quantia = centavos(valor.text())
            nome = descricao.text().strip()
            if quantia <= 0 or not nome:
                raise ValueError("Informe uma descrição e um valor maior que zero.")
            movimento = MovimentoInvestimento(
                item.id if item else uuid4().hex, tipo.currentData(), nome, data.date().toPython(), quantia,
            )
            registros = [registro for registro in self.base.investimentos if registro.id != movimento.id]
            if not self._gravar_base(replace(self.base, investimentos=[*registros, movimento])):
                return False
            self._atualizar_investimentos()
            return True

        form.executar(salvar)

    def _pendencia_selecionada(self) -> Pendencia | None:
        linha = self.grade_pendencias.currentRow()
        return self.pendencias_visiveis[linha] if 0 <= linha < len(self.pendencias_visiveis) else None

    def _revisar_pendencia(self):
        item = self._pendencia_selecionada()
        if item is None or item.decisao:
            return
        linha_atual = self.grade_pendencias.currentRow()
        sugestao = sugerir_revisao(item)
        form = Formulario(self, "Conferir lançamento histórico")
        fonte = f"{item.origem} · " if item.origem else ""
        form.aviso(f"{fonte}{item.aba} · linha {item.linha}\n{item.motivos}")
        descricao = form.texto("Descrição", item.descricao)
        tipo = form.escolha("Tipo", (("Selecione", None), *TIPOS), sugestao.tipo)
        data = form.texto("Vencimento", data_br(sugestao.vencimento) if sugestao.vencimento else "")
        data.setPlaceholderText("dd/mm/aaaa")
        data.setMaxLength(10)
        confirmar_data = None
        if sugestao.vencimento is None:
            origem_data = f"A data na planilha é {data_br(item.data)}, fora do mês da aba." if item.data else (
                "A planilha não traz uma data válida."
            )
            form.aviso(f"{origem_data} Informe o vencimento que você conferiu.")
            confirmar_data = QCheckBox("Confirmei o vencimento desta linha")
            form.layout.addRow(confirmar_data)
        previsto = form.texto("Valor previsto (R$)", valor_editavel(sugestao.previsto))
        realizado = form.texto("Valor realizado (R$)", valor_editavel(sugestao.realizado))
        confirmar_realizado = None
        if sugestao.confirmar_realizado:
            form.aviso("Há um valor realizado na origem sem marcação de baixa. Confira se ele corresponde ao pagamento ou recebimento.")
            confirmar_realizado = QCheckBox("Conferi o valor realizado na origem")
            form.layout.addRow(confirmar_realizado)
        data_baixa = form.texto("Data efetiva da baixa")
        data_baixa.setPlaceholderText("dd/mm/aaaa, se confirmada")
        data_baixa.setMaxLength(10)
        essencial = form.escolha("Essencialidade da despesa", ESSENCIALIDADE)
        categoria, valor_categoria = seletor_categoria(essencial, tipo=tipo)
        form.layout.addRow("Categoria", categoria)
        dados_originais = dados_da_pendencia(item.dados_originais)
        if dados_originais:
            dados = QPlainTextEdit(dados_originais)
            dados.setReadOnly(True)
            dados.setMaximumHeight(110)
            form.layout.addRow("Dados de origem", dados)
        registro_anterior = next((
            registro for registro in self.base.lancamentos
            if registro.id == item.id or item.id.startswith(f"{registro.id}-")
        ), None)
        if registro_anterior:
            form.aviso(
                f"Registro atual desta origem — {registro_anterior.descricao}, {data_br(registro_anterior.data)}, "
                f"previsto {moeda(registro_anterior.previsto_centavos)} e realizado {moeda(registro_anterior.realizado_centavos)}."
            )

        def ler_data(texto: str, rotulo: str) -> date:
            try:
                return datetime.strptime(texto.strip(), "%d/%m/%Y").date()
            except ValueError:
                raise ValueError(f"Informe {rotulo} como dd/mm/aaaa.") from None

        def salvar():
            if not descricao.text().strip():
                raise ValueError("Informe a descrição do lançamento.")
            if tipo.currentData() is None:
                raise ValueError("Selecione se a linha representa uma receita ou uma despesa.")
            vencimento = ler_data(data.text(), "o vencimento")
            if confirmar_data is not None and not confirmar_data.isChecked():
                raise ValueError("Confirme o vencimento conferido para esta linha.")
            valor_previsto = centavos(previsto.text()) if previsto.text().strip() else None
            valor_realizado = centavos(realizado.text()) if realizado.text().strip() else None
            if valor_previsto is None and valor_realizado is None:
                raise ValueError("Informe ao menos um valor previsto ou realizado conferido.")
            efetiva = ler_data(data_baixa.text(), "a data efetiva da baixa") if data_baixa.text().strip() else None
            if efetiva is not None and valor_realizado is None:
                raise ValueError("Uma baixa confirmada precisa do valor realizado.")
            if valor_realizado is not None and confirmar_realizado is not None and not confirmar_realizado.isChecked():
                raise ValueError("Confirme o valor realizado que você conferiu na origem.")
            if registro_anterior and registro_anterior.data_baixa:
                raise ValueError("Esta linha já tem uma baixa confirmada. Confira o lançamento existente antes de substituí-lo.")
            registro = Lancamento(
                id=registro_anterior.id if registro_anterior else item.id, tipo=tipo.currentData(),
                descricao=descricao.text().strip(), data=vencimento, previsto_centavos=valor_previsto,
                realizado_centavos=valor_realizado, status="Realizado" if valor_realizado is not None else "Previsto",
                aba=item.aba, linha=item.linha, origem=item.origem, dados_originais=item.dados_originais,
                data_baixa=efetiva,
                categoria=valor_categoria(), essencial=essencial.currentData() if tipo.currentData() == "Despesa" else None,
            )
            base = replace(
                self.base,
                lancamentos=[x for x in self.base.lancamentos if x.id != registro.id] + [registro],
                pendencias=[replace(x, decisao="Importada") if x.id == item.id else x for x in self.base.pendencias],
            )
            return self._gravar_base(base)

        if form.executar(salvar):
            self._selecionar_proxima_pendencia(linha_atual)

    def _ignorar_pendencia(self):
        item = self._pendencia_selecionada()
        if item is None or item.decisao:
            return
        linha_atual = self.grade_pendencias.currentRow()
        if QMessageBox.question(
            self, "Descartar da importação", f"Marcar {item.aba}, linha {item.linha}, como descartada?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
        ) == QMessageBox.StandardButton.Yes:
            gravada = self._gravar_base(replace(self.base, pendencias=[
                replace(x, decisao="Descartada") if x.id == item.id else x for x in self.base.pendencias
            ]))
            if gravada:
                self._selecionar_proxima_pendencia(linha_atual)

    def _selecionar_proxima_pendencia(self, linha_atual: int) -> None:
        if self.grade_pendencias.currentRow() < 0 and self.pendencias_visiveis:
            self.grade_pendencias.setCurrentCell(min(linha_atual, len(self.pendencias_visiveis) - 1), 0)

    def _importar_historico(self):
        from importar import incorporar
        from .migracao import ler_historico

        caminho, _ = QFileDialog.getOpenFileName(
            self, "Selecionar histórico de 2025 e 2026", "", "Planilha Excel (*.xlsx)",
            options=QFileDialog.Option.DontUseNativeDialog,
        )
        if not caminho:
            return
        try:
            origem = Path(caminho).resolve()
            if origem == self.repositorio.caminho:
                raise ValueError("Escolha a planilha histórica que deu origem à base de trabalho.")
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                anterior = self.base
                base = deepcopy(anterior)
                novos = incorporar(base, ler_historico(origem))
            finally:
                QApplication.restoreOverrideCursor()
            if novos:
                lancamentos = base.lancamentos[len(anterior.lancamentos):]
                pendencias = base.pendencias[len(anterior.pendencias):]
                if not self._confirmar_importacao(lancamentos, pendencias):
                    return
                if self.base is not anterior:
                    raise ValueError("A base mudou durante a prévia. Abra a importação novamente para atualizar a conferência.")
                caminho_base = self.repositorio.caminho
                if caminho_base.exists():
                    instante = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                    self.repositorio.criar_backup(caminho_base.parent / "backups" / f"pré-importação-{instante}.xlsx")
                if not self._gravar_base(base):
                    return
        except Exception as erro:
            QMessageBox.warning(self, "Falha na importação", str(erro))
            return
        self._mostrar_status(f"{sum(v for (_, tipo), v in novos.items() if tipo == 'importados')} novos lançamentos"
                             f" · {sum(v for (_, tipo), v in novos.items() if tipo == 'em revisão')} em revisão")

    def _confirmar_importacao(self, lancamentos, pendencias) -> bool:
        dialogo = QDialog(self)
        dialogo.setWindowTitle("Prévia da importação")
        dialogo.resize(940, 520)
        layout = QVBoxLayout(dialogo)
        layout.addWidget(QLabel(
            f"{len(lancamentos)} novos lançamentos · {len(pendencias)} linhas vão para revisão. "
            "Os totais da prévia incluem apenas os novos lançamentos válidos."
        ))
        abas = QTabWidget()
        layout.addWidget(abas)

        def tabela(titulo, cabecalhos, linhas, esticar):
            grade = QTableWidget(len(linhas), len(cabecalhos))
            grade.setHorizontalHeaderLabels(cabecalhos)
            grade.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            for linha, valores in enumerate(linhas):
                for coluna, valor in enumerate(valores):
                    item = QTableWidgetItem(str(valor))
                    item.setToolTip(str(valor))
                    grade.setItem(linha, coluna, item)
            grade.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            grade.horizontalHeader().setSectionResizeMode(esticar, QHeaderView.ResizeMode.Stretch)
            abas.addTab(grade, titulo)

        meses = defaultdict(list)
        for item in lancamentos:
            meses[item.data.year, item.data.month].append(item)
        revisoes = Counter((item.ano, item.mes) for item in pendencias)
        totais = []
        for ano, mes in sorted(meses.keys() | revisoes.keys()):
            registros = meses[ano, mes]
            total = calcular_totais(registros)
            totais.append((f"{mes:02d}/{ano}", len(registros), moeda(total.entradas_previstas),
                           moeda(total.entradas_realizadas), moeda(total.saidas_previstas),
                           moeda(total.saidas_realizadas), revisoes[ano, mes]))
        tabela("Totais mensais", ("Mês", "Novos", "Receitas previstas", "Receitas realizadas",
                                  "Despesas previstas", "Despesas realizadas", "Em revisão"), totais, 0)
        tabela("Lançamentos", ("Data", "Tipo", "Descrição", "Previsto", "Realizado", "Aba", "Linha"),
               [(data_br(item.data), item.tipo, item.descricao, moeda(item.previsto_centavos),
                 moeda(item.realizado_centavos), item.aba, item.linha) for item in lancamentos], 2)
        tabela("Em revisão", ("Aba", "Linha", "Descrição", "Motivo"),
               [(item.aba, item.linha, item.descricao, item.motivos) for item in pendencias], 3)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Confirmar importação")
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setDefault(True)
        botoes.accepted.connect(dialogo.accept)
        botoes.rejected.connect(dialogo.reject)
        layout.addWidget(botoes)
        return dialogo.exec() == QDialog.DialogCode.Accepted

    def _mostrar_status(self, mensagem: str = "") -> None:
        rascunhos = len(self.rascunhos)
        if not mensagem and self.abas.currentIndex() == 0:
            total = len(self.visiveis)
            rotulo = "lançamento" if total == 1 else "lançamentos"
            mensagem = f"{total} {rotulo} no filtro"
        if rascunhos:
            rotulo = "rascunho" if rascunhos == 1 else "rascunhos"
            mensagem += (" · " if mensagem else "") + f"{rascunhos} {rotulo} por salvar"
        self.status.setText(mensagem)

    def _salvar(self) -> bool:
        if any(not descricao.strip() for descricao in self.rascunhos.values()):
            QMessageBox.warning(self, "Descrição obrigatória", "Preencha a descrição dos lançamentos editados.")
            return False
        nova_base = self.base
        if self.rascunhos:
            nova_base = replace(self.base, lancamentos=[
                replace(item, descricao=self.rascunhos[item.id].strip())
                if item.id in self.rascunhos else item
                for item in self.base.lancamentos
            ])
        try:
            self.repositorio.salvar(nova_base)
        except Exception as erro:
            QMessageBox.warning(self, "Falha ao salvar o XLSX", str(erro))
            return False
        self.base = nova_base
        if self.rascunhos:
            self.rascunhos.clear()
            self._atualizar_listas()
        self._mostrar_status("XLSX salvo")
        return True

    def _criar_backup(self) -> None:
        dialogo = QFileDialog(self, "Criar backup da versão gravada")
        dialogo.setOption(QFileDialog.Option.DontUseNativeDialog)
        dialogo.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialogo.setNameFilter("Planilha Excel (*.xlsx)")
        dialogo.setDefaultSuffix("xlsx")
        dialogo.selectFile("ControleFinanceiro-backup.xlsx")
        if not dialogo.exec():
            return
        destino = Path(dialogo.selectedFiles()[0])
        if destino.suffix.lower() != ".xlsx":
            QMessageBox.warning(self, "Extensão do backup", "Escolha um nome com a extensão .xlsx.")
            return
        try:
            self.repositorio.criar_backup(destino)
        except Exception as erro:
            QMessageBox.warning(self, "Falha ao criar backup", str(erro))
            return
        self._mostrar_status("Backup da versão gravada criado")

    def _restaurar_backup(self) -> None:
        caminho, _ = QFileDialog.getOpenFileName(
            self, "Selecionar backup", "", "Planilha Excel (*.xlsx)",
            options=QFileDialog.Option.DontUseNativeDialog,
        )
        if not caminho:
            return
        aviso = "A versão selecionada substituirá o XLSX de trabalho."
        if self.rascunhos:
            aviso += " Os rascunhos serão descartados se a restauração for concluída."
        confirmacao = QMessageBox.question(
            self, "Restaurar backup", aviso,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirmacao != QMessageBox.StandardButton.Yes:
            return
        try:
            self.base = self.repositorio.restaurar(Path(caminho))
        except Exception as erro:
            QMessageBox.warning(self, "Falha ao restaurar backup", str(erro))
            return
        self.rascunhos.clear()
        self._carregar_anos()
        self._atualizar_listas()
        self._mostrar_status("Backup restaurado")

    def _acompanhar_windows(self, esquema: Qt.ColorScheme) -> None:
        if self.preferencias.value("aparencia/tema", "", str) not in TEMAS:
            self._aplicar_tema("escuro" if esquema == Qt.ColorScheme.Dark else "claro")

    def _alternar_tema(self) -> None:
        tema = "escuro" if self.tema == "claro" else "claro"
        self.preferencias.setValue("aparencia/tema", tema)
        self.preferencias.sync()
        self._aplicar_tema(tema)

    def _colorir_saldo_anterior(self) -> None:
        cores = TEMAS[self.tema]
        tom = "receita" if self.saldo_anterior > 0 else "despesa" if self.saldo_anterior < 0 else "texto"
        self.valores_resumo[0].setStyleSheet(f"color: {cores[tom]};")

    def _aplicar_tema(self, tema: str) -> None:
        self.tema = tema
        self.retrato_paru.tema(tema)
        self._colorir_saldo_anterior()
        cores = TEMAS[tema]
        self.planejamento.grafico.cores = cores
        self.planejamento.grafico.reduzir_movimento = self.reduzir_movimento
        self.planejamento.grafico.update()
        self.balao_paru.setStyleSheet(
            f"QLabel#balaoParu {{ background: {cores['realce']}; color: {cores['texto']}; "
            f"border: 1px solid {cores['borda']}; border-radius: 12px; padding: 14px; }}"
        )
        paleta = QPalette()
        for papel, cor in {
            QPalette.ColorRole.Window: "fundo",
            QPalette.ColorRole.WindowText: "texto",
            QPalette.ColorRole.Base: "painel",
            QPalette.ColorRole.AlternateBase: "fundo",
            QPalette.ColorRole.Text: "texto",
            QPalette.ColorRole.Button: "painel",
            QPalette.ColorRole.ButtonText: "texto",
            QPalette.ColorRole.Highlight: "realce",
            QPalette.ColorRole.HighlightedText: "texto",
            QPalette.ColorRole.ToolTipBase: "painel",
            QPalette.ColorRole.ToolTipText: "texto",
            QPalette.ColorRole.PlaceholderText: "secundario",
            QPalette.ColorRole.Link: "acao",
            QPalette.ColorRole.Mid: "borda",
            QPalette.ColorRole.Light: "realce",
            QPalette.ColorRole.Dark: "borda",
        }.items():
            paleta.setColor(papel, QColor(cores[cor]))
        for papel in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
            paleta.setColor(QPalette.ColorGroup.Disabled, papel, QColor(cores["secundario"]))
        QApplication.setPalette(paleta)
        self.setStyleSheet(
            f"""
            #titulo {{ font-size: 25px; font-weight: 650; }}
            #status, #resumo, #rotuloIndicador {{ color: {cores['secundario']}; }}
            #indicadores {{ background: {cores['painel']}; border-radius: 9px; border-left: 4px solid {cores['acao']}; }}
            #filtrosLaterais, #painelRelatorio {{ background: {cores['painel']}; border-radius: 9px; }}
            #tituloPainel {{ font-weight: 650; padding-bottom: 4px; }}
            QLabel[tom="receita"] {{ color: {cores['receita']}; }}
            QLabel[tom="despesa"] {{ color: {cores['despesa']}; }}
            QLabel[tom="saldo"] {{ color: {cores['acao']}; }}
            #saldoDestaque {{ color: {cores['acao']}; font-size: 25px; font-weight: 700; }}
            #valorIndicador {{ font-size: 18px; font-weight: 600; }}
            QTabBar::tab {{ color: {cores['secundario']}; padding: 10px 16px; border-bottom: 2px solid transparent; }}
            QTabBar::tab:selected {{ color: {cores['acao']}; border-bottom-color: {cores['acao']}; font-weight: 650; }}
            QTabBar::tab:hover:!selected {{ background: {cores['realce']}; }}
            QTabWidget::pane {{ border: 0; border-top: 1px solid {cores['borda']}; }}
            QPushButton, QComboBox, QLineEdit, QDateEdit, QSpinBox, QDoubleSpinBox {{
                background: {cores['painel']}; border: 1px solid {cores['borda']};
                border-radius: 6px; padding: 5px 9px; min-height: 20px;
            }}
            QPushButton:hover:enabled {{ background: {cores['realce']}; border-color: {cores['acao']}; }}
            QPushButton:pressed:enabled {{ border-color: {cores['acao']}; }}
            QPushButton:disabled {{ color: {cores['secundario']}; background: {cores['fundo']}; }}
            QPushButton:focus, QComboBox:focus, QLineEdit:focus, QDateEdit:focus {{ border-color: {cores['acao']}; }}
            QTableWidget, QPlainTextEdit {{ border: 1px solid {cores['borda']}; border-radius: 5px; }}
            QTableWidget {{ gridline-color: {cores['borda']}; }}
            QPushButton#principal {{
                color: {cores['sobre_acao']}; background: {cores['acao']};
                border: 2px solid {cores['acao']}; border-radius: 5px;
            }}
            QPushButton#principal:focus {{ border-color: {cores['sobre_acao']}; }}
            QPushButton#principal:pressed {{ border-color: {cores['borda']}; }}
            QLineEdit:focus, QComboBox:focus, QTableWidget:focus, QPlainTextEdit:focus {{
                border: 1px solid {cores['acao']};
            }}
            QHeaderView::section {{
                color: {cores['texto']}; background: {cores['painel']};
                border: 0; border-bottom: 1px solid {cores['borda']};
                padding: 8px 5px; font-weight: 600;
            }}
            """
        )
        acao = "Tema claro" if tema == "escuro" else "Tema escuro"
        simbolo = "☀" if tema == "escuro" else "☾"
        self.botao_tema.setText(f"{simbolo}  {acao}")
        self.botao_tema.setAccessibleName(f"Ativar {acao.lower()}")
        self.botao_tema.setToolTip(f"Ativar {acao.lower()}")
        self._colorir_tipos()
        self.painel_dashboard.aplicar_tema(cores)
        for grafico in (self.grafico_inicio, self.liquido_inicio):
            grafico.cores = cores
            grafico.update()

    def _colorir_tipos(self) -> None:
        cores = TEMAS[self.tema]
        hoje = date.today()
        for linha, lancamento in enumerate(self.visiveis):
            tipo = "receita" if lancamento.tipo == "Receita" else "despesa"
            self.grade.item(linha, 1).setForeground(QColor(cores[tipo]))
            descricao = self.grade.item(linha, 2)
            descricao.setBackground(QColor(cores[f"fundo_{tipo}"]))
            descricao.setForeground(QColor(cores["texto"]))
            _, cores_situacao = situacao_visual(lancamento, hoje)
            if cores_situacao:
                fundo, frente = cores_situacao
                situacao = self.grade.item(linha, 5)
                situacao.setBackground(QColor(fundo))
                situacao.setForeground(QColor(frente))
                fonte = situacao.font()
                fonte.setBold(True)
                situacao.setFont(fonte)

    def closeEvent(self, evento: QCloseEvent) -> None:
        if not self.rascunhos:
            evento.accept()
            return
        escolha = QMessageBox.question(
            self, "Descrições em edição", "Deseja salvar as alterações antes de sair?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if escolha == QMessageBox.StandardButton.Discard:
            evento.accept()
        elif escolha == QMessageBox.StandardButton.Save and self._salvar():
            evento.accept()
        else:
            evento.ignore()


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Conta Certa")
    parser.add_argument("--base", type=Path, help="Caminho do XLSX operacional")
    parser.add_argument("--ano", type=int, choices=range(1900, 2100), metavar="ANO",
                        help="Ano selecionado ao abrir o aplicativo")
    opcoes = parser.parse_args(argumentos)
    aplicativo = QApplication([sys.argv[0]])
    aplicativo.setApplicationName("Controle Financeiro Pessoal")
    aplicativo.setOrganizationName("ControleFinanceiro")
    aplicativo.setStyle("Fusion")
    aplicativo.setFont(QFont("Segoe UI", 10))

    try:
        caminho = opcoes.base.expanduser().resolve() if opcoes.base else caminho_padrao()
        repositorio = Repositorio(caminho)
        with repositorio.bloqueio():
            janela = Janela(repositorio, repositorio.carregar(), QSettings())
            if opcoes.ano is not None:
                janela._ir_para_data(date(opcoes.ano, date.today().month, 1))
            janela.show()
            return aplicativo.exec()
    except Exception as erro:
        QMessageBox.critical(None, "Controle financeiro — falha na abertura", str(erro))
        return 1
