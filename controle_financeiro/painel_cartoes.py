"""Cadastro de cartões, consulta de faturas e registro de pagamentos."""

from datetime import date
from typing import Callable

from PySide6.QtCore import QDate, QLocale, QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .cartoes import (
    CompraCartao,
    Fatura,
    editar_compra,
    faturas,
    mover_parcela,
    primeiro_vencimento,
    ratear_principal,
    registrar_compra,
    registrar_pagamento,
    salvar_cartao,
)
from .dados import Base


def _moeda(centavos: int) -> str:
    reais, resto = divmod(abs(centavos), 100)
    sinal = "−" if centavos < 0 else ""
    return f"{sinal}R$ {reais:,}".replace(",", ".") + f",{resto:02d}"


def _data(valor: date) -> str:
    return valor.strftime("%d/%m/%Y")


def _campo_data(valor: date) -> QDateEdit:
    campo = QDateEdit(QDate(valor.year, valor.month, valor.day))
    campo.setDisplayFormat("dd/MM/yyyy")
    campo.setCalendarPopup(True)
    return campo


def _campo_contagem(valor: int, maximo: int) -> QSpinBox:
    campo = QSpinBox()
    campo.setRange(1, maximo)
    campo.setValue(valor)
    return campo


def _campo_moeda(centavos: int = 0) -> QDoubleSpinBox:
    campo = QDoubleSpinBox()
    campo.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    campo.setPrefix("R$ ")
    campo.setDecimals(2)
    campo.setMaximum(999_999_999.99)
    campo.setGroupSeparatorShown(True)
    campo.setValue(centavos / 100)
    return campo


def _centavos(campo: QDoubleSpinBox) -> int:
    return round(campo.value() * 100)


def _tabela(headers: tuple[str, ...], esticar: int) -> QTableWidget:
    tabela = QTableWidget(0, len(headers))
    tabela.setHorizontalHeaderLabels(headers)
    tabela.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    tabela.setAlternatingRowColors(True)
    tabela.setWordWrap(False)
    tabela.verticalHeader().hide()
    cabecalho = tabela.horizontalHeader()
    cabecalho.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    cabecalho.setSectionResizeMode(esticar, QHeaderView.ResizeMode.Stretch)
    return tabela


def _preencher(tabela: QTableWidget, linhas: list[tuple[str, ...]], monetarias: set[int]) -> None:
    with QSignalBlocker(tabela):
        tabela.clearContents()
        tabela.setRowCount(len(linhas))
        tabela.setCurrentCell(-1, -1)
        for indice, linha in enumerate(linhas):
            for coluna, valor in enumerate(linha):
                item = QTableWidgetItem(valor)
                item.setToolTip(valor)
                if coluna in monetarias:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                tabela.setItem(indice, coluna, item)


class PainelCartoes(QWidget):
    def __init__(self, ao_salvar: Callable[[Base], bool]):
        super().__init__()
        self.ao_salvar = ao_salvar
        self.base = Base()
        self.faturas_visiveis = []
        self.parcelas_visiveis = []
        self._montar()
        self.atualizar(self.base)

    def _montar(self) -> None:
        layout = QVBoxLayout(self)
        linha_cartao = QHBoxLayout()
        self.cartao = QComboBox()
        rotulo = QLabel("Cartão")
        rotulo.setBuddy(self.cartao)
        linha_cartao.addWidget(rotulo)
        linha_cartao.addWidget(self.cartao, 1)
        cadastrar = QPushButton("Novo cartão")
        cadastrar.clicked.connect(lambda: self._form_cartao(novo=True))
        linha_cartao.addWidget(cadastrar)
        self.editar_cartao = QPushButton("Editar cartão")
        self.editar_cartao.clicked.connect(lambda: self._form_cartao())
        linha_cartao.addWidget(self.editar_cartao)
        self.adicionar_compra = QPushButton("Nova compra")
        self.adicionar_compra.clicked.connect(lambda: self._form_compra())
        linha_cartao.addWidget(self.adicionar_compra)
        layout.addLayout(linha_cartao)

        linha_fatura = QHBoxLayout()
        self.fatura = QComboBox()
        self.compra = QComboBox()
        for texto, seletor in (("Fatura", self.fatura), ("Compra", self.compra)):
            rotulo = QLabel(texto)
            rotulo.setBuddy(seletor)
            linha_fatura.addWidget(rotulo)
            linha_fatura.addWidget(seletor, 1)
        self.apenas_parceladas = QCheckBox("Apenas parceladas")
        self.apenas_parceladas.toggled.connect(self._atualizar_fatura)
        linha_fatura.addWidget(self.apenas_parceladas)
        layout.addLayout(linha_fatura)

        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        layout.addWidget(self.resumo)
        self.resumo_compra = QLabel()
        self.resumo_compra.setWordWrap(True)
        layout.addWidget(self.resumo_compra)
        self.itens = _tabela(
            ("Compra", "Parcela", "Data da compra", "Nesta fatura", "Principal pago", "Valor original", "Saldo parcelado"),
            0,
        )
        self.itens.setAccessibleName("Itens e parcelas da fatura")
        layout.addWidget(self.itens, 3)
        acoes = QHBoxLayout()
        self.editar_compra = QPushButton("Editar compra selecionada")
        self.editar_compra.clicked.connect(self._abrir_edicao_compra)
        acoes.addWidget(self.editar_compra)
        self.mover = QPushButton("Mover parcela selecionada")
        self.mover.clicked.connect(self._form_mover)
        acoes.addWidget(self.mover)
        acoes.addStretch()
        self.pagar = QPushButton("Registrar pagamento")
        self.pagar.clicked.connect(self._form_pagamento)
        acoes.addWidget(self.pagar)
        layout.addLayout(acoes)

        self.rotulo_pagamentos = QLabel("Pagamentos da fatura")
        layout.addWidget(self.rotulo_pagamentos)
        self.pagamentos = _tabela(
            ("Data efetiva", "Desembolso", "Principal baixado", "Juros", "Multa", "Desconto", "Motivo"), 6,
        )
        self.pagamentos.setAccessibleName("Pagamentos por data efetiva")
        layout.addWidget(self.pagamentos, 2)
        self.cartao.currentIndexChanged.connect(self._atualizar_cartao)
        self.fatura.currentIndexChanged.connect(self._atualizar_fatura)
        self.compra.currentIndexChanged.connect(self._atualizar_fatura)
        self.itens.currentCellChanged.connect(self._atualizar_acoes)

    def atualizar(self, base: Base) -> None:
        anterior = self.cartao.currentData()
        self.base = base
        with QSignalBlocker(self.cartao):
            self.cartao.clear()
            for cartao in sorted(self.base.cartoes, key=lambda item: item.nome.casefold()):
                self.cartao.addItem(cartao.nome, cartao.id)
            indice = self.cartao.findData(anterior)
            self.cartao.setCurrentIndex(indice if indice >= 0 else (0 if base.cartoes else -1))
        self._atualizar_cartao()

    def _cartao_atual(self):
        return next((item for item in self.base.cartoes if item.id == self.cartao.currentData()), None)

    def _atualizar_cartao(self, *_: int) -> None:
        cartao = self._cartao_atual()
        self.editar_cartao.setEnabled(cartao is not None)
        self.adicionar_compra.setEnabled(cartao is not None)
        self.faturas_visiveis = [
            fatura for fatura in faturas(self.base) if cartao and fatura.cartao_id == cartao.id
        ]
        atual = self.fatura.currentData()
        hoje = date.today()
        futura = next((item for item in self.faturas_visiveis if item.vencimento >= hoje), None)
        pendente = next((item for item in self.faturas_visiveis if item.saldo_centavos > 0), None)
        with QSignalBlocker(self.fatura):
            self.fatura.clear()
            for fatura in self.faturas_visiveis:
                indicador = " · Próxima" if fatura == futura else ""
                self.fatura.addItem(f"{_data(fatura.vencimento)}{indicador}", fatura.vencimento.isoformat())
            if self.faturas_visiveis:
                padrao = futura or pendente or self.faturas_visiveis[-1]
                indice = self.fatura.findData(atual)
                self.fatura.setCurrentIndex(
                    indice if indice >= 0 else self.fatura.findData(padrao.vencimento.isoformat())
                )
        compra_atual = self.compra.currentData()
        compras = [
            compra for compra in self.base.compras if cartao and compra.cartao_id == cartao.id
        ]
        with QSignalBlocker(self.compra):
            self.compra.clear()
            self.compra.addItem("Todas as compras", "")
            for compra in sorted(compras, key=lambda item: (item.descricao.casefold(), item.data_compra)):
                self.compra.addItem(f"{compra.descricao} · {_data(compra.data_compra)}", compra.id)
            indice = self.compra.findData(compra_atual)
            self.compra.setCurrentIndex(max(0, indice))
        self._atualizar_fatura()

    def _fatura_atual(self) -> Fatura | None:
        indice = self.fatura.currentIndex()
        return self.faturas_visiveis[indice] if indice >= 0 else None

    def _atualizar_fatura(self, *_: int) -> None:
        fatura = self._fatura_atual()
        self.parcelas_visiveis = []
        self.resumo_compra.hide()
        itens = []
        pagamentos = []
        if fatura is not None:
            self.resumo.setText(
                f"{fatura.status}  ·  Total {_moeda(fatura.total_centavos)}  ·  "
                f"Principal baixado {_moeda(fatura.principal_pago_centavos)}  ·  "
                f"Em aberto {_moeda(fatura.saldo_centavos)}"
            )
            compras = {compra.id: compra for compra in self.base.compras}
            saldos = {compra_id: 0 for compra_id in compras}
            for ciclo in self.faturas_visiveis:
                rateado = ratear_principal(ciclo)
                for parcela in ciclo.parcelas:
                    saldos[parcela.compra_id] += parcela.valor_centavos - rateado[parcela.id]
            rateio = ratear_principal(fatura)
            filtrada = self.compra.currentData()
            if filtrada:
                compra = compras[filtrada]
                proxima = next((item for item in self.faturas_visiveis if item.vencimento >= date.today()), None)
                valor_proxima = sum(
                    parcela.valor_centavos for parcela in proxima.parcelas if parcela.compra_id == filtrada
                ) if proxima else 0
                self.resumo_compra.setText(
                    f"{compra.descricao}  ·  Valor original {_moeda(compra.valor_centavos)}  ·  "
                    f"Saldo parcelado {_moeda(saldos[compra.id])}  ·  Na próxima fatura {_moeda(valor_proxima)}"
                )
                self.resumo_compra.show()
            for parcela in fatura.parcelas:
                if filtrada and parcela.compra_id != filtrada:
                    continue
                compra = compras[parcela.compra_id]
                if self.apenas_parceladas.isChecked() and compra.quantidade_parcelas == 1:
                    continue
                self.parcelas_visiveis.append(parcela)
                itens.append((
                    compra.descricao, f"{parcela.numero}/{compra.quantidade_parcelas}", _data(compra.data_compra),
                    _moeda(parcela.valor_centavos), _moeda(rateio[parcela.id]), _moeda(compra.valor_centavos),
                    _moeda(saldos[compra.id]),
                ))
            for pagamento in sorted(fatura.pagamentos, key=lambda item: item.data_pagamento):
                pagamentos.append((
                    _data(pagamento.data_pagamento), _moeda(pagamento.total_centavos),
                    _moeda(pagamento.principal_centavos), _moeda(pagamento.juros_centavos),
                    _moeda(pagamento.multa_centavos), _moeda(pagamento.desconto_centavos), pagamento.motivo,
                ))
        else:
            self.resumo.setText(
                "Cadastre um cartão para começar." if self._cartao_atual() is None
                else "Registre uma compra para gerar a primeira fatura."
            )
        _preencher(self.itens, itens, {3, 4, 5, 6})
        _preencher(self.pagamentos, pagamentos, {1, 2, 3, 4, 5})
        self.rotulo_pagamentos.setVisible(fatura is not None)
        self.rotulo_pagamentos.setText("Pagamentos da fatura" if pagamentos else "Nenhum pagamento nesta fatura.")
        self.pagamentos.setVisible(bool(pagamentos))
        self.pagar.setEnabled(fatura is not None and fatura.saldo_centavos > 0)
        self._atualizar_acoes()

    def _atualizar_acoes(self, *_: int) -> None:
        selecionada = 0 <= self.itens.currentRow() < len(self.parcelas_visiveis)
        self.editar_compra.setEnabled(selecionada)
        self.mover.setEnabled(selecionada)

    def _formulario(
        self,
        titulo: str,
        campos: list[tuple[str, QWidget]],
        atualizar: Callable[[], Base],
        *,
        confira_faturas: bool = False,
    ) -> None:
        dialogo = QDialog(self)
        dialogo.setWindowTitle(titulo)
        dialogo.setMinimumWidth(405)
        layout = QFormLayout(dialogo)
        for rotulo, widget in campos:
            if rotulo:
                layout.addRow(rotulo, widget)
            else:
                layout.addRow(widget)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Salvar")
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        layout.addRow(botoes)

        def salvar() -> None:
            try:
                nova = atualizar()
            except ValueError as erro:
                QMessageBox.warning(dialogo, titulo, str(erro))
                return
            if confira_faturas and not self._confirmar_impacto(dialogo, nova):
                return
            if self.ao_salvar(nova):
                if self.base is not nova:
                    self.atualizar(nova)
                dialogo.accept()

        botoes.accepted.connect(salvar)
        botoes.rejected.connect(dialogo.reject)
        dialogo.exec()

    def _form_cartao(self, *, novo: bool = False) -> None:
        cartao = None if novo else self._cartao_atual()
        nome = QLineEdit(cartao.nome if cartao else "")
        fechamento = _campo_contagem(cartao.dia_fechamento if cartao else 10, 31)
        vencimento = _campo_contagem(cartao.dia_vencimento if cartao else 20, 31)
        nota = QLabel(
            "Compras no fechamento entram na fatura atual. Dias ausentes usam o último dia do mês."
            if novo else "As novas compras usam os dias atualizados. As faturas já atribuídas são preservadas."
        )
        nota.setWordWrap(True)
        self._formulario(
            "Novo cartão" if novo else "Editar cartão",
            [("Nome", nome), ("Dia de fechamento", fechamento), ("Dia de vencimento", vencimento), ("", nota)],
            lambda: salvar_cartao(
                self.base, nome.text(), fechamento.value(), vencimento.value(), id=cartao.id if cartao else "",
            ),
        )

    def _abrir_edicao_compra(self) -> None:
        parcela = self.parcelas_visiveis[self.itens.currentRow()]
        compra = next(item for item in self.base.compras if item.id == parcela.compra_id)
        self._form_compra(compra)

    def _form_compra(self, compra: CompraCartao | None = None) -> None:
        cartao = self._cartao_atual()
        if cartao is None:
            return
        descricao = QLineEdit(compra.descricao if compra else "")
        data_compra = _campo_data(compra.data_compra if compra else date.today())
        valor = _campo_moeda(compra.valor_centavos if compra else 0)
        quantidade = _campo_contagem(compra.quantidade_parcelas if compra else 1, 999)
        categoria = QComboBox()
        categoria.setEditable(True)
        categoria.addItems((
            "", "Lanches/Passeios", "Compras", "Supermercado", "Assinaturas",
            "Educação", "Dívidas", "Consertos e urgências", "Investimento",
        ))
        if compra:
            categoria.setCurrentText(compra.categoria)
        essencial = QComboBox()
        essencial.addItem("Não essencial", False)
        essencial.addItem("Essencial", True)
        if compra and compra.essencial:
            essencial.setCurrentIndex(1)
        tags = QLineEdit(compra.tags if compra else "")
        tags.setPlaceholderText("Ex.: Contas de casa, Assinaturas")
        recalcular = QCheckBox("Recalcular as datas de vencimento pela data da compra")
        previa = QLabel()

        def atualizar_previa() -> None:
            try:
                vencimento = primeiro_vencimento(cartao, data_compra.date().toPython())
                previa.setText(_data(vencimento))
            except ValueError:
                previa.setText("Data fora do calendário aceito")

        campos = [
            ("Descrição", descricao), ("Data da compra", data_compra), ("Valor total", valor),
            ("Número de parcelas", quantidade), ("Categoria", categoria),
            ("Essencialidade", essencial), ("Tags", tags),
        ]
        if compra:
            campos.append(("", recalcular))
        else:
            campos.append(("Primeira fatura", previa))
            data_compra.dateChanged.connect(atualizar_previa)
            atualizar_previa()

        def candidato() -> Base:
            valores = {
                "descricao": descricao.text(),
                "data_compra": data_compra.date().toPython(),
                "valor_centavos": _centavos(valor),
                "quantidade_parcelas": quantidade.value(),
                "categoria": categoria.currentText(),
                "essencial": essencial.currentData(),
                "tags": tags.text(),
            }
            if compra:
                return editar_compra(self.base, compra.id, recalcular=recalcular.isChecked(), **valores)
            return registrar_compra(self.base, cartao_id=cartao.id, **valores)

        self._formulario("Editar compra" if compra else "Nova compra", campos, candidato, confira_faturas=bool(compra))

    def _form_mover(self) -> None:
        parcela = self.parcelas_visiveis[self.itens.currentRow()]
        vencimento = _campo_data(parcela.vencimento)
        seguintes = QCheckBox("Mover esta parcela e as seguintes")
        self._formulario(
            "Mover parcela",
            [("Novo vencimento", vencimento), ("", seguintes)],
            lambda: mover_parcela(
                self.base, parcela.id, vencimento.date().toPython(), seguintes=seguintes.isChecked(),
            ),
            confira_faturas=True,
        )

    def _form_pagamento(self) -> None:
        fatura = self._fatura_atual()
        if fatura is None:
            return
        efetuado = _campo_data(date.today())
        principal = _campo_moeda(fatura.saldo_centavos)
        juros = _campo_moeda()
        multa = _campo_moeda()
        desconto = _campo_moeda()
        motivo = QLineEdit()
        desembolso = QLabel()

        def atualizar_desembolso() -> None:
            total = _centavos(principal) + _centavos(juros) + _centavos(multa) - _centavos(desconto)
            desembolso.setText(_moeda(total))

        for campo in (principal, juros, multa, desconto):
            campo.valueChanged.connect(atualizar_desembolso)
        atualizar_desembolso()
        self._formulario(
            f"Pagamento da fatura de {_data(fatura.vencimento)}",
            [("Data efetiva", efetuado), ("Principal baixado", principal), ("Juros", juros),
             ("Multa", multa), ("Desconto", desconto), ("Motivo do ajuste", motivo),
             ("Desembolso", desembolso)],
            lambda: registrar_pagamento(
                self.base, cartao_id=fatura.cartao_id, vencimento=fatura.vencimento,
                data_pagamento=efetuado.date().toPython(), principal_centavos=_centavos(principal),
                juros_centavos=_centavos(juros), multa_centavos=_centavos(multa),
                desconto_centavos=_centavos(desconto), motivo=motivo.text(),
            ),
        )

    def _confirmar_impacto(self, dialogo: QDialog, nova: Base) -> bool:
        antigas = {(item.cartao_id, item.vencimento): item for item in faturas(self.base)}
        propostas = {(item.cartao_id, item.vencimento): item for item in faturas(nova)}
        compras = {item.id: item.descricao for item in nova.compras}
        mudancas = []
        for chave, antiga in antigas.items():
            if not antiga.principal_pago_centavos or chave not in propostas:
                continue
            proposta = propostas[chave]
            antes, depois = ratear_principal(antiga), ratear_principal(proposta)
            if antes == depois and antiga.saldo_centavos == proposta.saldo_centavos:
                continue
            mudancas.append(
                f"Fatura de {_data(antiga.vencimento)} · saldo {_moeda(antiga.saldo_centavos)} "
                f"→ {_moeda(proposta.saldo_centavos)}"
            )
            parcelas = {item.id: item for item in (*antiga.parcelas, *proposta.parcelas)}
            for id_parcela, parcela in parcelas.items():
                inicial, final = antes.get(id_parcela, 0), depois.get(id_parcela, 0)
                if inicial != final:
                    mudancas.append(
                        f"{compras[parcela.compra_id]}, parcela {parcela.numero} · "
                        f"{_moeda(inicial)} → {_moeda(final)}"
                    )
        if not mudancas:
            return True
        aviso = QMessageBox(dialogo)
        aviso.setWindowTitle("Impacto nas faturas com pagamentos")
        aviso.setText("Revise o novo saldo e o rateio do principal antes de salvar.")
        aviso.setInformativeText("\n".join(mudancas[:6]))
        if len(mudancas) > 6:
            aviso.setDetailedText("\n".join(mudancas))
        aviso.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        aviso.setDefaultButton(QMessageBox.StandardButton.No)
        return aviso.exec() == QMessageBox.StandardButton.Yes
