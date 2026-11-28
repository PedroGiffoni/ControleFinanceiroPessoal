"""Relatórios locais e gráficos do Controle Financeiro Pessoal."""

from __future__ import annotations

from calendar import monthrange
from datetime import date
from pathlib import Path

from PySide6.QtCore import QDate, QEasingCurve, QLineF, QRectF, QSignalBlocker, Qt, QVariantAnimation
from PySide6.QtGui import QBrush, QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDateEdit, QFileDialog, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QMessageBox, QPushButton, QStackedWidget, QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .dados import Base, Lancamento
from .categorias import CATEGORIAS
from .movimento import Transicao
from .dashboard import (
    Filtro, Totais, calcular_totais, categoria_de, composicao, consultar, evolucao,
    forma_cartao, intervalo_anual, juros, juros_previstos, periodo,
)


SERIES = ("Entradas previstas", "Entradas realizadas", "Saídas previstas", "Saídas realizadas")
MESES = ("Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
         "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro")
COLUNAS_LANCAMENTOS = ("Data", "Descrição", "Tipo", "Categoria", "Previsto", "Realizado", "Situação")
PADRAO = {"painel": "#FFFFFF", "texto": "#132535", "borda": "#C5D5E4",
          "receita": "#176147", "despesa": "#9F3146"}


def _moeda(centavos: int | None) -> str:
    if centavos is None:
        return "—"
    reais, fracao = divmod(abs(centavos), 100)
    sinal = "−" if centavos < 0 else ""
    return f"{sinal}R$ {reais:,}".replace(",", ".") + f",{fracao:02d}"


def _data(valor: date) -> str:
    return valor.strftime("%d/%m/%Y")


def _seletor(opcoes, rotulo: str) -> QComboBox:
    combo = QComboBox()
    combo.setAccessibleName(rotulo)
    for texto, valor in opcoes:
        combo.addItem(texto, valor)
    return combo


def _atualizar_opcoes(combo: QComboBox, opcoes, padrao=None) -> None:
    atual = combo.currentData()
    with QSignalBlocker(combo):
        combo.clear()
        for texto, valor in opcoes:
            combo.addItem(texto, valor)
        indice = combo.findData(atual)
        if indice < 0 and padrao is not None:
            indice = combo.findData(padrao)
        combo.setCurrentIndex(max(0, indice))


def _tabela(cabecalhos, coluna_elastica: int = 0) -> QTableWidget:
    tabela = QTableWidget(0, len(cabecalhos))
    tabela.setHorizontalHeaderLabels(cabecalhos)
    tabela.setAlternatingRowColors(True)
    tabela.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    tabela.verticalHeader().hide()
    tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    tabela.horizontalHeader().setSectionResizeMode(coluna_elastica, QHeaderView.ResizeMode.Stretch)
    return tabela


def _preencher(tabela: QTableWidget, linhas) -> None:
    tabela.clearContents()
    tabela.setRowCount(len(linhas))
    for linha, valores in enumerate(linhas):
        for coluna, valor in enumerate(valores):
            item = QTableWidgetItem(valor)
            item.setToolTip(valor)
            tabela.setItem(linha, coluna, item)


def _linha_lancamento(lancamento: Lancamento) -> tuple[str, ...]:
    situacao = lancamento.status
    if lancamento.data > date.today() and lancamento.realizado_centavos is None:
        situacao = f"{situacao} · futuro"
    cartao = forma_cartao(lancamento) and not lancamento.aba
    descricao = f"{lancamento.descricao} · {lancamento.origem}" if cartao else lancamento.descricao
    realizado = _moeda(lancamento.realizado_centavos)
    if cartao and lancamento.realizado_centavos is not None:
        realizado += " · rateado"
    return (_data(lancamento.data), descricao, lancamento.tipo, categoria_de(lancamento),
            _moeda(lancamento.previsto_centavos), realizado, situacao)


def _painel_relatorio():
    painel = QWidget()
    painel.setObjectName("painelRelatorio")
    painel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    layout = QVBoxLayout(painel)
    layout.setContentsMargins(12, 10, 12, 10)
    return painel, layout


class GraficoAnimado(QWidget):
    def __init__(self):
        super().__init__()
        self.reduzir_movimento = False
        self.progresso = 1.0
        self.animacao = QVariantAnimation(self)
        self.animacao.setDuration(480)
        self.animacao.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animacao.setStartValue(0.0)
        self.animacao.setEndValue(1.0)
        self.animacao.valueChanged.connect(self._avancar)

    def _avancar(self, progresso):
        self.progresso = progresso
        self.update()

    def _progresso_do_item(self, indice, quantidade):
        atraso = 0.25 * indice / max(1, quantidade - 1)
        return min(1.0, max(0.0, (self.progresso - atraso) / 0.75))

    def redesenhar(self):
        self.animacao.stop()
        if self.reduzir_movimento or not self.isVisible():
            self._avancar(1.0)
        else:
            self._avancar(0.0)
            self.animacao.start()


class Barras(GraficoAnimado):
    def __init__(self, modo="barras"):
        super().__init__()
        self.modo = modo
        self.cores = PADRAO
        self.grupos: list[tuple[str, Totais]] = []
        self.setMinimumHeight(145)
        self.setMouseTracking(True)
        self.setAccessibleName("Gráfico de barras. Os valores estão nas tabelas do dashboard.")

    def mouseMoveEvent(self, evento) -> None:
        deslocamento = evento.position().x() - 14
        largura = self.width() - 28
        if not self.grupos or not 0 <= deslocamento < largura:
            self.setToolTip("")
            return
        indice = int(deslocamento / largura * len(self.grupos))
        rotulo, totais = self.grupos[indice]
        if self.modo == "saldo":
            self.setToolTip(f"{rotulo}\nCaixa projetado {_moeda(totais.entradas_realizadas)}")
            return
        linhas = [f"{serie} {_moeda(valor)}" for serie, valor in zip(SERIES, totais.series(), strict=True)]
        self.setToolTip("\n".join((rotulo, *linhas)))

    def paintEvent(self, _evento) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(self.cores["painel"]))
        painter.setPen(QColor(self.cores["texto"]))
        if not self.grupos or not any(any(totais.series()) for _, totais in self.grupos):
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Sem valores para exibir")
            return
        def serie(totais):
            if self.modo == "saldo":
                return (totais.entradas_realizadas,)
            if self.modo == "linhas":
                return (totais.entradas_realizadas, totais.saidas_realizadas)
            if self.modo == "liquido":
                return (totais.entradas_realizadas - totais.saidas_realizadas,)
            return totais.series()

        valores = [valor for _, totais in self.grupos for valor in serie(totais)]
        if not any(valores):
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Sem valores realizados no período")
            return
        minimo, maximo = min(0, min(valores)), max(0, max(valores))
        area = QRectF(14, 12, self.width() - 28, self.height() - 40)
        altura = area.height() / (maximo - minimo)
        linha_zero = area.top() + maximo * altura
        largura_grupo = area.width() / len(self.grupos)
        largura_barra = min(28, largura_grupo / 5)
        passo_legenda = max(1, 25 // max(1, int(largura_grupo)))
        painter.setPen(QColor(self.cores["borda"]))
        painter.drawLine(QLineF(area.left(), linha_zero, area.right(), linha_zero))
        anteriores = {}
        revelado_ate = area.left() + area.width() * self.progresso
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for indice, (rotulo, totais) in enumerate(self.grupos):
            meio = area.left() + (indice + 0.5) * largura_grupo
            progresso_item = self._progresso_do_item(indice, len(self.grupos))
            for indice_serie, valor in enumerate(serie(totais)):
                if self.modo == "linhas":
                    cor = QColor("#4C9BB9" if indice_serie == 0 else "#D45A9C")
                    ponto = (meio, linha_zero - valor * altura)
                    painter.setPen(QPen(cor, 2))
                    if indice_serie in anteriores:
                        x, y = anteriores[indice_serie]
                        if revelado_ate > x:
                            proporcao = min(1.0, (revelado_ate - x) / largura_grupo)
                            painter.drawLine(QLineF(x, y, x + proporcao * (ponto[0] - x),
                                                   y + proporcao * (ponto[1] - y)))
                    if meio <= revelado_ate:
                        painter.drawEllipse(QRectF(ponto[0] - 2, ponto[1] - 2, 4, 4))
                    anteriores[indice_serie] = ponto
                    continue
                if valor == 0:
                    continue
                cor = QColor(self.cores["receita" if indice_serie < 2 else "despesa"])
                estilo = Qt.BrushStyle.BDiagPattern if indice_serie % 2 == 0 else Qt.BrushStyle.SolidPattern
                x = meio + (indice_serie - 2) * largura_barra
                if self.modo in ("liquido", "saldo"):
                    cor = QColor("#4C9BB9" if valor > 0 else "#D45A9C")
                    estilo = Qt.BrushStyle.SolidPattern
                    x = meio - largura_barra / 2
                y = linha_zero - max(0, valor) * altura * progresso_item
                painter.fillRect(QRectF(x, y, max(1.0, largura_barra - 1), abs(valor) * altura * progresso_item),
                                 QBrush(cor, estilo))
            if indice % passo_legenda == 0:
                painter.setPen(QColor(self.cores["texto"]))
                painter.drawText(QRectF(meio - 25, area.bottom() + 5, 50, 20),
                                 Qt.AlignmentFlag.AlignCenter, rotulo)


def _cor_categoria(indice: int) -> QColor:
    return QColor.fromHsv((204 + 137 * indice) % 360, 155, 194)


class RankingCategorias(GraficoAnimado):
    def __init__(self):
        super().__init__()
        self.cores = PADRAO
        self.partes: list[tuple[str, int]] = []
        self.setMinimumHeight(145)
        self.setAccessibleName("Ranking das seis categorias com maiores valores. A tabela inclui todas as categorias.")

    def paintEvent(self, _evento) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(self.cores["painel"]))
        partes = self.partes[:6]
        maior = max((abs(valor) for _, valor in partes), default=0)
        if not maior:
            painter.setPen(QColor(self.cores["texto"]))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Sem valores para exibir")
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        altura = self.height() / len(partes)
        largura = self.width() - 12
        for indice, (categoria, valor) in enumerate(partes):
            y = indice * altura
            painter.setPen(QColor(self.cores["texto"]))
            painter.drawText(QRectF(6, y, largura, altura * 0.52), Qt.AlignmentFlag.AlignVCenter,
                             painter.fontMetrics().elidedText(categoria, Qt.TextElideMode.ElideRight, int(largura)))
            progresso_item = self._progresso_do_item(indice, len(partes))
            painter.fillRect(QRectF(6, y + altura * 0.62, largura * abs(valor) / maior * progresso_item,
                                    altura * 0.22), _cor_categoria(indice))


class PainelDashboard(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.base = Base()
        self.lancamentos: list[Lancamento] = []
        self.lancamentos_comparacao: list[list[Lancamento]] = [[], []]
        hoje = date.today()
        self.ano, self.mes, self.tipo = hoje.year, hoje.month, ""
        self.periodo_lateral = None
        self.reduzir_movimento = False
        self.transicao = Transicao(self)
        self._montar()

    def _montar(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 0)
        filtros = QGridLayout()
        self.escala = _seletor((("Anual", "anual"), ("Mensal", "mensal"), ("Diária", "diaria")), "Visão")
        self.dia = QDateEdit(QDate.currentDate())
        self.dia.setAccessibleName("Dia da consulta")
        self.dia.setDisplayFormat("dd/MM/yyyy")
        self.dia.setCalendarPopup(True)
        self.ano_consulta = _seletor((), "Ano da consulta")
        self.mes_consulta = _seletor((), "Mês e ano da consulta")
        self.seletor_periodo = QStackedWidget()
        self.controles_periodo = {
            "anual": ("Ano", self.ano_consulta),
            "mensal": ("Mês", self.mes_consulta),
            "diaria": ("Dia", self.dia),
        }
        for _, controle in self.controles_periodo.values():
            self.seletor_periodo.addWidget(controle)
        self.rotulo_periodo = QLabel()
        self.categoria = _seletor((("Todas", ""),), "Categoria")
        self.essencialidade = _seletor((
            ("Todas", ""), ("Essenciais", "essencial"), ("Não essenciais", "nao_essencial"),
            ("Sem classificação", "sem_classificacao"),
        ), "Essencialidade")
        self.grupo = _seletor((
            ("Todos", ""), ("Contas da casa", "casa"), ("Assinaturas", "assinatura"), ("Cartões", "cartao"),
        ), "Grupo")
        self.cartao = _seletor((("Todos", ""),), "Cartão")
        for indice, (titulo, controle) in enumerate((
            ("Visão", self.escala), ("", self.seletor_periodo), ("Categoria", self.categoria),
            ("Essencialidade", self.essencialidade), ("Grupo", self.grupo), ("Cartão", self.cartao),
        )):
            rotulo = QLabel(titulo) if titulo else self.rotulo_periodo
            rotulo.setBuddy(controle)
            filtros.addWidget(rotulo, indice // 3, (indice % 3) * 2)
            filtros.addWidget(controle, indice // 3, (indice % 3) * 2 + 1)
            filtros.setColumnStretch((indice % 3) * 2 + 1, 1)
        layout.addLayout(filtros)
        self.periodo_label = QLabel()
        linha_periodo = QHBoxLayout()
        linha_periodo.addWidget(self.periodo_label, 1)
        exportar = QPushButton("Exportar recorte")
        exportar.clicked.connect(self._exportar)
        linha_periodo.addWidget(exportar)
        layout.addLayout(linha_periodo)
        self.abas = QTabWidget()
        self.abas.addTab(self._visao_geral(), "Visão geral")
        self.lista = _tabela(COLUNAS_LANCAMENTOS, 1)
        self.abas.addTab(self.lista, "Lançamentos")
        self.abas.addTab(self._comparacao(), "Comparação anual")
        self.abas.addTab(self._montar_juros(), "Juros")
        self.abas.currentChanged.connect(self._animar_graficos_visiveis)
        layout.addWidget(self.abas, 1)

        for controle in (self.escala, self.categoria, self.grupo, self.cartao):
            controle.currentIndexChanged.connect(self._recalcular)
        self.essencialidade.currentIndexChanged.connect(self._alterar_essencialidade)
        self.dia.dateChanged.connect(lambda dia: self._escolher_data(dia.toPython()))
        self.mes_consulta.currentIndexChanged.connect(self._escolher_mes)
        self.ano_consulta.currentIndexChanged.connect(self._escolher_ano)

    def _visao_geral(self) -> QWidget:
        pagina = QWidget()
        layout = QVBoxLayout(pagina)
        faixa = QHBoxLayout()
        self.indicadores = []
        self.cartoes_indicadores = []
        for titulo, tom in (("Entradas", "receita"), ("Saídas", "despesa"), ("Movimento líquido", "saldo")):
            painel, conteudo = _painel_relatorio()
            conteudo.addWidget(QLabel(titulo))
            valor = QLabel("—")
            valor.setObjectName("valorIndicador")
            valor.setProperty("tom", tom)
            previsao = QLabel()
            previsao.setObjectName("rotuloIndicador")
            conteudo.addWidget(valor)
            conteudo.addWidget(previsao)
            faixa.addWidget(painel, 1)
            self.indicadores.append((valor, previsao))
            self.cartoes_indicadores.append(painel)
        layout.addLayout(faixa)
        regioes = QHBoxLayout()
        coluna = QVBoxLayout()
        painel_movimentos, movimentos = _painel_relatorio()
        titulo = QLabel("Evolução de entradas e saídas")
        titulo.setObjectName("tituloPainel")
        movimentos.addWidget(titulo)
        self.barras = Barras("linhas")
        movimentos.addWidget(self.barras, 1)
        legenda = QLabel("Azul · entradas realizadas     Rosa · saídas realizadas")
        legenda.setWordWrap(True)
        movimentos.addWidget(legenda)
        coluna.addWidget(painel_movimentos, 3)
        painel_liquido, liquido = _painel_relatorio()
        titulo_liquido = QLabel("Movimento líquido por período")
        titulo_liquido.setObjectName("tituloPainel")
        liquido.addWidget(titulo_liquido)
        self.barras_liquido = Barras("liquido")
        liquido.addWidget(self.barras_liquido, 1)
        coluna.addWidget(painel_liquido, 2)
        painel_categorias, categorias = _painel_relatorio()
        titulo_categorias = QLabel("Valores por categoria")
        titulo_categorias.setObjectName("tituloPainel")
        categorias.addWidget(titulo_categorias)
        cabecalho = QHBoxLayout()
        self.composicao_tipo = _seletor((("Saídas", "Despesa"), ("Entradas", "Receita")), "Tipo da composição")
        self.composicao_valor = _seletor((("Realizado", True), ("Previsto", False)), "Valor da composição")
        cabecalho.addWidget(self.composicao_tipo)
        cabecalho.addWidget(self.composicao_valor)
        categorias.addLayout(cabecalho)
        self.pizza = RankingCategorias()
        composicao_visual = QHBoxLayout()
        categorias.addWidget(self.pizza, 2)
        self.legenda_pizza = _tabela(("Categoria", "Valor"))
        self.legenda_pizza.setMinimumHeight(80)
        composicao_visual.addWidget(self.legenda_pizza, 2)
        categorias.addLayout(composicao_visual, 1)
        regioes.addLayout(coluna, 3)
        regioes.addWidget(painel_categorias, 2)
        layout.addLayout(regioes, 1)
        self.composicao_tipo.currentIndexChanged.connect(self._atualizar_composicao)
        self.composicao_valor.currentIndexChanged.connect(self._atualizar_composicao)
        return pagina

    def _comparacao(self) -> QWidget:
        pagina = QWidget()
        layout = QVBoxLayout(pagina)
        controles = QHBoxLayout()
        self.ano_a = _seletor((), "Primeiro ano")
        self.ano_b = _seletor((), "Segundo ano")
        self.modo_comparacao = _seletor((("Mesmo intervalo", False), ("Anos completos", True)), "Intervalo da comparação")
        for texto, seletor in (("Primeiro ano", self.ano_a), ("Segundo ano", self.ano_b), ("Período", self.modo_comparacao)):
            label = QLabel(texto)
            label.setBuddy(seletor)
            controles.addWidget(label)
            controles.addWidget(seletor)
            seletor.currentIndexChanged.connect(self._recalcular_comparacao)
        controles.addStretch(1)
        layout.addLayout(controles)
        self.periodo_comparacao = QLabel()
        self.periodo_comparacao.setWordWrap(True)
        layout.addWidget(self.periodo_comparacao)
        topo = QHBoxLayout()
        self.totais_comparacao = _tabela(("Indicador", "Primeiro ano", "Segundo ano"))
        self.totais_comparacao.setMinimumHeight(150)
        topo.addWidget(self.totais_comparacao, 2)
        self.barras_comparacao = Barras()
        topo.addWidget(self.barras_comparacao, 1)
        layout.addLayout(topo)
        self.lista_comparacao = _tabela(COLUNAS_LANCAMENTOS, 1)
        self.ano_detalhe = _seletor((("Lançamentos do primeiro ano", 0), ("Lançamentos do segundo ano", 1)),
                                   "Ano para detalhamento")
        self.ano_detalhe.currentIndexChanged.connect(self._atualizar_detalhe_comparacao)
        layout.addWidget(self.ano_detalhe)
        layout.addWidget(self.lista_comparacao, 1)
        return pagina

    def _montar_juros(self) -> QWidget:
        pagina = QWidget()
        layout = QVBoxLayout(pagina)
        self.resumo_juros = QLabel()
        self.resumo_juros.setWordWrap(True)
        layout.addWidget(self.resumo_juros)
        self.lista_juros = _tabela(("Data", "Lançamento ou fatura", "Tipo", "Juros"), 1)
        layout.addWidget(self.lista_juros, 1)
        return pagina

    def aplicar_tema(self, cores: dict) -> None:
        for grafico in (self.barras, self.barras_liquido, self.pizza, self.barras_comparacao):
            grafico.cores = {**PADRAO, **cores}
            grafico.update()

    def definir_movimento_reduzido(self, reduzir: bool):
        self.reduzir_movimento = reduzir
        if reduzir:
            self.transicao.finalizar()
        for grafico in (self.barras, self.barras_liquido, self.pizza, self.barras_comparacao):
            grafico.reduzir_movimento = reduzir
            if reduzir:
                grafico.redesenhar()

    def _animar_graficos_visiveis(self, _indice: int):
        if self.reduzir_movimento or not self.isVisible():
            return
        if self.abas.currentIndex() == 0:
            self.transicao.exibir_em_sequencia(self.cartoes_indicadores, inicio=0.64, intervalo=55)
        else:
            self.transicao.exibir(self.abas.currentWidget())
        for grafico in (self.barras, self.barras_liquido, self.pizza, self.barras_comparacao):
            if grafico.isVisible():
                grafico.redesenhar()

    def animar_entrada(self):
        self._animar_graficos_visiveis(self.abas.currentIndex())

    def finalizar_transicao(self):
        self.transicao.finalizar()

    def atualizar(self, base: Base, ano: int, mes: int, tipo: str = "") -> None:
        self.base, self.tipo = base, tipo
        if self.periodo_lateral != (ano, mes):
            self.ano, self.mes = ano, mes
            self.periodo_lateral = (ano, mes)
        nomes = {cartao.nome for cartao in base.cartoes}
        self._atualizar_categorias()
        _atualizar_opcoes(self.cartao, [("Todos", ""), *((nome, nome) for nome in sorted(nomes, key=str.casefold))])
        anos = {ano - 1, ano, self.ano, 2025, 2026, *(lancamento.data.year for lancamento in base.lancamentos)}
        anos.update(item.vencimento.year for item in base.parcelas)
        anos.update(item.inicio.year for item in base.recorrencias)
        with QSignalBlocker(self.dia):
            self.dia.setDateRange(QDate(min(anos), 1, 1), QDate(max(anos), 12, 31))
        opcoes = [(str(valor), valor) for valor in sorted(anos)]
        _atualizar_opcoes(self.ano_consulta, opcoes, self.ano)
        _atualizar_opcoes(self.mes_consulta, [
            (f"{nome} de {ano_opcao}", ano_opcao * 100 + numero)
            for ano_opcao in sorted(anos) for numero, nome in enumerate(MESES, 1)
        ], self.ano * 100 + self.mes)
        self._sincronizar_data(self.ano, self.mes, self.dia.date().day())
        ano_a, ano_b = (2025, 2026) if ano in (2025, 2026) else (ano - 1, ano)
        _atualizar_opcoes(self.ano_a, opcoes, ano_a)
        _atualizar_opcoes(self.ano_b, opcoes, ano_b)
        if tipo in ("Receita", "Despesa"):
            with QSignalBlocker(self.composicao_tipo):
                self.composicao_tipo.setCurrentIndex(self.composicao_tipo.findData(tipo))
        self.composicao_tipo.setEnabled(not tipo)
        self._recalcular()

    def _atualizar_categorias(self):
        filtro = self.essencialidade.currentData()
        classes = {"essencial": (True,), "nao_essencial": (False,), "sem_classificacao": (None,)}.get(
            filtro, (True, False, None),
        )
        categorias = {nome for classe in classes for nome in CATEGORIAS.get(classe, ())}
        categorias.update(
            categoria_de(item) for item in (*self.base.lancamentos, *self.base.compras, *self.base.recorrencias)
            if item.essencial in classes
        )
        _atualizar_opcoes(self.categoria, [("Todas", ""), *((nome, nome) for nome in sorted(categorias, key=str.casefold))])

    def _alterar_essencialidade(self):
        self._atualizar_categorias()
        self._recalcular()

    def _sincronizar_data(self, ano: int, mes: int, dia: int) -> None:
        self.ano, self.mes = ano, mes
        with QSignalBlocker(self.dia), QSignalBlocker(self.mes_consulta), QSignalBlocker(self.ano_consulta):
            self.dia.setDate(QDate(ano, mes, min(dia, monthrange(ano, mes)[1])))
            self.mes_consulta.setCurrentIndex(self.mes_consulta.findData(ano * 100 + mes))
            self.ano_consulta.setCurrentIndex(self.ano_consulta.findData(ano))

    def _escolher_data(self, data: date) -> None:
        self._sincronizar_data(data.year, data.month, data.day)
        self._recalcular()

    def _escolher_mes(self) -> None:
        ano, mes = divmod(self.mes_consulta.currentData(), 100)
        self._sincronizar_data(ano, mes, self.dia.date().day())
        self._recalcular()

    def _escolher_ano(self) -> None:
        self._sincronizar_data(self.ano_consulta.currentData(), self.mes, self.dia.date().day())
        self._recalcular()

    def _filtro(self) -> Filtro:
        return Filtro(self.tipo, self.categoria.currentData(), self.essencialidade.currentData(),
                      self.grupo.currentData(), self.cartao.currentData())

    def _periodo(self) -> tuple[date, date]:
        return periodo(self.ano, self.mes, self.escala.currentData(), self.dia.date().day())

    def _exportar(self):
        from .exportacao import exportar

        nome, formato = QFileDialog.getSaveFileName(
            self, "Exportar recorte do Dashboard", "Conta Certa - relatório.xlsx",
            "Excel (*.xlsx);;CSV (*.csv);;PDF (*.pdf)",
        )
        if not nome:
            return
        destino = Path(nome)
        if not destino.suffix:
            destino = destino.with_suffix({"Excel": ".xlsx", "CSV": ".csv", "PDF": ".pdf"}[formato.split()[0]])
        if destino.resolve() == getattr(self, "arquivo_operacional", None):
            QMessageBox.warning(self, "Exportar", "Escolha um arquivo diferente da base operacional.")
            return
        inicio, fim = self._periodo()
        contexto = (self.periodo_label.text(),
                    f"Tipo: {self.tipo or 'Todos'} · Categoria: {self.categoria.currentText()} · "
                    f"Essencialidade: {self.essencialidade.currentText()} · Grupo: {self.grupo.currentText()} · "
                    f"Cartão: {self.cartao.currentText()}",
                    "Acordos seguem o mesmo recorte de lançamentos. Juros contratuais e saldo em aberto são colunas separadas.")
        parcelas = {item.id: item for item in self.base.parcelas_acordo}
        linhas = []
        acordos = []
        for item in self.lancamentos:
            data_br, descricao, tipo, categoria, _, _, situacao = _linha_lancamento(item)
            previsto = item.previsto_liquido_centavos
            pago = item.realizado_centavos
            linhas.append((data_br, descricao, tipo, categoria, previsto / 100 if previsto is not None else None,
                           pago / 100 if pago is not None else None, situacao))
            if parcela := parcelas.get(item.id):
                acordos.append((data_br, descricao, parcela.principal_centavos / 100,
                                parcela.juros_centavos / 100, (parcela.total_centavos if pago is None else 0) / 100))
        try:
            exportar(destino, contexto, COLUNAS_LANCAMENTOS, linhas, acordos)
        except (OSError, ValueError) as erro:
            QMessageBox.warning(self, "Falha na exportação", str(erro))

    def _recalcular(self) -> None:
        rotulo, controle = self.controles_periodo[self.escala.currentData()]
        self.rotulo_periodo.setText(rotulo)
        self.rotulo_periodo.setBuddy(controle)
        self.seletor_periodo.setCurrentWidget(controle)
        inicio, fim = self._periodo()
        self.periodo_label.setText(f"{_data(inicio)} a {_data(fim)} · Lançamentos na data prevista ou no vencimento da fatura")
        self.lancamentos = consultar(self.base, inicio, fim, self._filtro())
        totais = calcular_totais(self.lancamentos)
        valores_anteriores = [(valor.text(), previsao.text()) for valor, previsao in self.indicadores]
        for (valor, previsao), (previsto, realizado) in zip(self.indicadores, (
            (totais.entradas_previstas, totais.entradas_realizadas),
            (totais.saidas_previstas, totais.saidas_realizadas),
            (totais.entradas_previstas - totais.saidas_previstas, totais.entradas_realizadas - totais.saidas_realizadas),
        ), strict=True):
            valor.setText(_moeda(realizado))
            previsao.setText(f"Previsto {_moeda(previsto)}")
        atualizados = [
            painel for painel, anterior, (valor, previsao) in
            zip(self.cartoes_indicadores, valores_anteriores, self.indicadores, strict=True)
            if anterior != (valor.text(), previsao.text())
        ]
        if atualizados and not self.reduzir_movimento:
            self.transicao.exibir_em_sequencia(atualizados, inicio=0.78, duracao=185, intervalo=35)
        self.barras.grupos = evolucao(self.lancamentos, inicio, fim, self.escala.currentData())
        self.barras.redesenhar()
        self.barras_liquido.grupos = self.barras.grupos
        self.barras_liquido.redesenhar()
        self._atualizar_composicao()
        _preencher(self.lista, [_linha_lancamento(lancamento) for lancamento in self.lancamentos])
        self._recalcular_comparacao()
        eventos = juros(self.base, inicio, fim)
        previstos = juros_previstos(self.base, inicio, fim)
        total = sum(evento.centavos for evento in eventos)
        total_previsto = sum(evento.centavos for evento in previstos)
        self.resumo_juros.setText(
            f"Juros previstos de acordos por vencimento: {_moeda(total_previsto)} · "
            f"Juros realizados por data da baixa: {_moeda(total)}"
        )
        linhas = [(evento.data, evento.descricao, tipo, _moeda(evento.centavos))
                  for tipo, lista in (("Previsto", previstos), ("Realizado", eventos)) for evento in lista]
        _preencher(self.lista_juros, [(_data(data), descricao, tipo, valor)
                                    for data, descricao, tipo, valor in sorted(linhas)])

    def _atualizar_composicao(self) -> None:
        self.pizza.partes = composicao(self.lancamentos, self.composicao_tipo.currentData(), self.composicao_valor.currentData())
        negativo = any(valor < 0 for _, valor in self.pizza.partes)
        self.pizza.setToolTip("As barras representam o valor absoluto de cada categoria." if negativo else "")
        self.pizza.redesenhar()
        _preencher(self.legenda_pizza, [(nome, _moeda(valor)) for nome, valor in self.pizza.partes])
        for indice in range(self.legenda_pizza.rowCount()):
            item = self.legenda_pizza.item(indice, 0)
            amostra = QPixmap(11, 11)
            amostra.fill(_cor_categoria(indice))
            item.setIcon(QIcon(amostra))

    def _recalcular_comparacao(self) -> None:
        anos = self.ano_a.currentData(), self.ano_b.currentData()
        if None in anos:
            return
        inicio, fim = self._periodo()
        completo = self.modo_comparacao.currentData()
        intervalos = [intervalo_anual(inicio, fim, ano, completo) for ano in anos]
        self.periodo_comparacao.setText("   |   ".join(f"{_data(de)} a {_data(ate)}" for de, ate in intervalos))
        self.lancamentos_comparacao = [consultar(self.base, de, ate, self._filtro()) for de, ate in intervalos]
        totais = [calcular_totais(lancamentos) for lancamentos in self.lancamentos_comparacao]
        self.totais_comparacao.setHorizontalHeaderLabels(("Indicador", str(anos[0]), str(anos[1])))
        _preencher(self.totais_comparacao, [(titulo, _moeda(a), _moeda(b))
                   for titulo, a, b in zip(SERIES, totais[0].series(), totais[1].series(), strict=True)])
        self.barras_comparacao.grupos = [(str(ano), total) for ano, total in zip(anos, totais, strict=True)]
        self.barras_comparacao.redesenhar()
        self._atualizar_detalhe_comparacao()

    def _atualizar_detalhe_comparacao(self) -> None:
        lancamentos = self.lancamentos_comparacao[self.ano_detalhe.currentData()]
        _preencher(self.lista_comparacao, [_linha_lancamento(lancamento) for lancamento in lancamentos])
