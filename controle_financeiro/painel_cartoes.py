"""Cadastro de cartões, consulta de faturas e registro de pagamentos."""

from dataclasses import replace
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
    ExcedenteFatura,
    Fatura,
    ParcelaCartao,
    cartao_na_data,
    compras_e_parcelas,
    editar_compra,
    faturas,
    mover_parcela,
    ratear_principal,
    registrar_pagamento,
    salvar_cartao,
    serie_assinatura,
)
from .dados import Base
from .formularios import seletor_categoria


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


class PainelFaturas(QWidget):
    def __init__(self, ao_salvar: Callable[[Base], bool], *, horizonte: date | None = None):
        super().__init__()
        self.ao_salvar = ao_salvar
        self.horizonte = horizonte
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
        self.pagar_parcela = QPushButton("Pagar parcela")
        self.pagar_parcela.clicked.connect(self._form_pagamento_parcela)
        acoes.addWidget(self.pagar_parcela)
        self.pagar = QPushButton("Registrar pagamento")
        self.pagar.clicked.connect(lambda: self._form_pagamento())
        acoes.addWidget(self.pagar)
        layout.addLayout(acoes)

        self.rotulo_pagamentos = QLabel("Pagamentos da fatura")
        layout.addWidget(self.rotulo_pagamentos)
        self.pagamentos = _tabela(
            ("Data efetiva", "Desembolso", "Principal baixado", "Juros", "Multa", "Desconto", "Motivo", "Parcela"), 6,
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
        self.faturas_visiveis = [
            fatura for fatura in faturas(self.base, horizonte=self.horizonte) if cartao and fatura.cartao_id == cartao.id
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
            compra for compra in compras_e_parcelas(self.base, self.horizonte)[0].values()
            if cartao and compra.cartao_id == cartao.id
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

    def selecionar_fatura(self, cartao_id: str, vencimento: date) -> bool:
        indice_cartao = self.cartao.findData(cartao_id)
        if indice_cartao < 0:
            return False
        self.cartao.setCurrentIndex(indice_cartao)
        indice_fatura = self.fatura.findData(vencimento.isoformat())
        if indice_fatura < 0:
            return False
        self.fatura.setCurrentIndex(indice_fatura)
        return True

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
                + (f"  ·  Crédito {_moeda(fatura.credito_centavos)}" if fatura.credito_centavos else "")
                + (f"  ·  Renegociado {_moeda(sum(fatura.coberturas.values()))}" if fatura.vinculos else "")
            )
            compras, _ = compras_e_parcelas(self.base, self.horizonte)
            saldos = {compra_id: 0 for compra_id in compras}
            for ciclo in self.faturas_visiveis:
                rateado = ratear_principal(ciclo)
                coberto = ciclo.coberturas
                for parcela in ciclo.parcelas:
                    saldos[parcela.compra_id] += parcela.valor_centavos - rateado[parcela.id] - coberto.get(parcela.id, 0)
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
            por_id = {parcela.id: parcela for parcela in fatura.parcelas}
            for pagamento in sorted(fatura.pagamentos, key=lambda item: item.data_pagamento):
                parcela = por_id.get(pagamento.parcela_id)
                destino = f"{compras[parcela.compra_id].descricao} ({parcela.numero})" if parcela else "Fatura"
                pagamentos.append((
                    _data(pagamento.data_pagamento), _moeda(pagamento.total_centavos),
                    _moeda(pagamento.principal_centavos), _moeda(pagamento.juros_centavos),
                    _moeda(pagamento.multa_centavos), _moeda(pagamento.desconto_centavos), pagamento.motivo, destino,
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
        linha = self.itens.currentRow()
        parcela = self.parcelas_visiveis[linha] if 0 <= linha < len(self.parcelas_visiveis) else None
        fatura = self._fatura_atual()
        self.pagar_parcela.setEnabled(
            fatura is not None and parcela is not None and fatura.saldo_parcela(parcela) > 0
        )
        editavel = parcela is not None and not serie_assinatura(parcela.compra_id)
        self.editar_compra.setEnabled(editavel)
        self.mover.setEnabled(editavel)

    def _formulario(
        self,
        titulo: str,
        campos: list[tuple[str, QWidget]],
        atualizar: Callable[[], Base],
        *,
        confira_faturas: bool = False,
        resolver_excedente: Callable[[], Base] | None = None,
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
            anterior = self.base
            try:
                nova = atualizar()
            except ExcedenteFatura as erro:
                if resolver_excedente is None:
                    QMessageBox.warning(dialogo, titulo, str(erro))
                    return
                escolha = QMessageBox.question(
                    dialogo, "Manter crédito na fatura",
                    f"{erro}\n\nManter o valor excedente como crédito na fatura original? "
                    "O pagamento real será preservado. O crédito aparecerá separado do saldo a pagar.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Cancel,
                )
                if escolha != QMessageBox.StandardButton.Yes:
                    return
                nova = resolver_excedente()
            except ValueError as erro:
                QMessageBox.warning(dialogo, titulo, str(erro))
                return
            if confira_faturas and not self._confirmar_impacto(dialogo, nova):
                return
            if self.base is not anterior:
                QMessageBox.warning(dialogo, titulo, "A base foi atualizada. Confira os dados antes de salvar novamente.")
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
        ciclo = _campo_data(date.today().replace(day=1))
        ciclo.setDisplayFormat("MM/yyyy")
        nome = QLineEdit(cartao.nome if cartao else "")
        vigente = cartao_na_data(self.base, cartao, date.today()) if cartao else None
        fechamento = _campo_contagem(vigente.dia_fechamento if vigente else 10, 31)
        vencimento = _campo_contagem(vigente.dia_vencimento if vigente else 20, 31)
        nota = QLabel(
            "Compras no fechamento entram na fatura atual. Dias ausentes usam o último dia do mês."
            if novo else "A regra vale para compras com data a partir do mês selecionado. "
            "As parcelas já atribuídas mantêm seus vencimentos."
        )
        nota.setWordWrap(True)
        campos = [("Nome", nome), ("Dia de fechamento", fechamento), ("Dia de vencimento", vencimento)]
        if cartao:
            def carregar_ciclo(data):
                regra = cartao_na_data(self.base, cartao, data.toPython().replace(day=1))
                fechamento.setValue(regra.dia_fechamento)
                vencimento.setValue(regra.dia_vencimento)

            ciclo.dateChanged.connect(carregar_ciclo)
            campos.insert(1, ("A partir do mês da compra", ciclo))
        campos.append(("", nota))
        self._formulario(
            "Novo cartão" if novo else "Editar cartão",
            campos,
            lambda: salvar_cartao(
                self.base, nome.text(), fechamento.value(), vencimento.value(), id=cartao.id if cartao else "",
                inicio=ciclo.date().toPython() if cartao else None,
            ),
        )

    def _abrir_edicao_compra(self) -> None:
        if not self.editar_compra.isEnabled():
            return
        parcela = self.parcelas_visiveis[self.itens.currentRow()]
        compra = next(item for item in self.base.compras if item.id == parcela.compra_id)
        self._form_compra(compra)

    def _form_compra(self, compra: CompraCartao) -> None:
        cartao = self._cartao_atual()
        if cartao is None:
            return
        descricao = QLineEdit(compra.descricao if compra else "")
        data_compra = _campo_data(compra.data_compra if compra else date.today())
        valor = _campo_moeda(compra.valor_centavos if compra else 0)
        quantidade = _campo_contagem(compra.quantidade_parcelas if compra else 1, 999)
        essencial = QComboBox()
        essencial.addItem("Selecione", None)
        essencial.addItem("Não essencial", False)
        essencial.addItem("Essencial", True)
        essencial.setCurrentIndex(essencial.findData(compra.essencial))
        categoria, valor_categoria = seletor_categoria(
            essencial, atual=compra.categoria, classe_original=compra.essencial,
        )
        tags = QLineEdit(compra.tags if compra else "")
        tags.setPlaceholderText("Ex.: Contas de casa, Assinaturas")
        recalcular = QCheckBox("Recalcular as datas de vencimento pela data da compra")

        campos = [
            ("Descrição", descricao), ("Data da compra", data_compra), ("Valor total", valor),
            ("Número de parcelas", quantidade), ("Essencialidade", essencial),
            ("Categoria", categoria), ("Tags", tags),
        ]
        campos.append(("", recalcular))

        def candidato(manter_credito=False) -> Base:
            valores = {
                "descricao": descricao.text(),
                "data_compra": data_compra.date().toPython(),
                "valor_centavos": _centavos(valor),
                "quantidade_parcelas": quantidade.value(),
                "categoria": valor_categoria(),
                "essencial": essencial.currentData(),
                "tags": tags.text(),
            }
            return editar_compra(self.base, compra.id, recalcular=recalcular.isChecked(),
                                 manter_credito=manter_credito, **valores)

        self._formulario("Editar compra", campos, candidato, confira_faturas=True,
                         resolver_excedente=lambda: candidato(True))

    def _form_mover(self) -> None:
        parcela = self.parcelas_visiveis[self.itens.currentRow()]
        vencimento = _campo_data(parcela.vencimento)
        seguintes = QCheckBox("Mover esta parcela e as seguintes")
        def candidato(manter_credito=False):
            return mover_parcela(self.base, parcela.id, vencimento.date().toPython(),
                                 seguintes=seguintes.isChecked(), manter_credito=manter_credito)

        self._formulario(
            "Mover parcela",
            [("Novo vencimento", vencimento), ("", seguintes)],
            candidato,
            confira_faturas=True,
            resolver_excedente=lambda: candidato(True),
        )

    def _form_pagamento_parcela(self) -> None:
        linha = self.itens.currentRow()
        if 0 <= linha < len(self.parcelas_visiveis):
            self._form_pagamento(self.parcelas_visiveis[linha])

    def _form_pagamento(self, parcela: ParcelaCartao | None = None) -> None:
        fatura = self._fatura_atual()
        if fatura is None:
            return
        efetuado = _campo_data(date.today())
        saldo = fatura.saldo_parcela(parcela) if parcela else fatura.saldo_centavos
        if saldo <= 0:
            return
        principal = _campo_moeda(saldo if parcela is None else 0)
        principal.setMaximum(saldo / 100)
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
        titulo = f"Pagamento da fatura de {_data(fatura.vencimento)}"
        campos = []
        if parcela:
            compras, _ = compras_e_parcelas(self.base, self.horizonte)
            compra = compras[parcela.compra_id]
            titulo = "Pagamento de parcela"
            campos.extend([
                ("Parcela", QLabel(f"{compra.descricao} ({parcela.numero}/{compra.quantidade_parcelas})")),
                ("Saldo da parcela", QLabel(_moeda(saldo))),
            ])
        self._formulario(
            titulo,
            campos + [("Data efetiva", efetuado), ("Principal baixado", principal), ("Juros", juros),
             ("Multa", multa), ("Desconto", desconto), ("Motivo do ajuste", motivo),
             ("Desembolso", desembolso)],
            lambda: registrar_pagamento(
                self.base, cartao_id=fatura.cartao_id, vencimento=fatura.vencimento,
                data_pagamento=efetuado.date().toPython(), principal_centavos=_centavos(principal),
                juros_centavos=_centavos(juros), multa_centavos=_centavos(multa),
                desconto_centavos=_centavos(desconto), motivo=motivo.text(),
                parcela_id=parcela.id if parcela else "",
            ),
        )

    def _confirmar_impacto(self, dialogo: QDialog, nova: Base) -> bool:
        antigas = {(item.cartao_id, item.vencimento): item for item in faturas(self.base, horizonte=self.horizonte)}
        propostas = {(item.cartao_id, item.vencimento): item for item in faturas(nova, horizonte=self.horizonte)}
        compras = {item.id: item.descricao for item in compras_e_parcelas(self.base, self.horizonte)[0].values()}
        compras.update({item.id: item.descricao for item in compras_e_parcelas(nova, self.horizonte)[0].values()})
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

class PainelCartoes(PainelFaturas):
    """Cadastro de cartões, separado das operações de fatura."""

    def _montar(self) -> None:
        layout = QVBoxLayout(self)
        linha = QHBoxLayout()
        self.cartao = QComboBox()
        rotulo = QLabel("Cartão")
        rotulo.setBuddy(self.cartao)
        linha.addWidget(rotulo)
        linha.addWidget(self.cartao, 1)
        novo = QPushButton("Novo cartão")
        novo.clicked.connect(lambda: self._form_cartao(novo=True))
        linha.addWidget(novo)
        self.editar_cartao = QPushButton("Editar cartão")
        self.editar_cartao.clicked.connect(lambda: self._form_cartao())
        linha.addWidget(self.editar_cartao)
        self.excluir = QPushButton("Excluir cartão")
        self.excluir.clicked.connect(self._excluir_cartao)
        linha.addWidget(self.excluir)
        layout.addLayout(linha)
        self.resumo = QLabel()
        layout.addWidget(self.resumo)
        layout.addStretch()
        self.cartao.currentIndexChanged.connect(self._atualizar_cartao)

    def _atualizar_cartao(self, *_: int) -> None:
        cartao = self._cartao_atual()
        self.editar_cartao.setEnabled(cartao is not None)
        self.excluir.setEnabled(cartao is not None)
        vigente = cartao_na_data(self.base, cartao, date.today()) if cartao else None
        self.resumo.setText(
            f"Fechamento no dia {vigente.dia_fechamento} · vencimento no dia {vigente.dia_vencimento}"
            if vigente else "Nenhum cartão cadastrado."
        )

    def _excluir_cartao(self):
        cartao = self._cartao_atual()
        if cartao is None:
            return
        if any(item.cartao_id == cartao.id for item in (
            *self.base.compras, *self.base.pagamentos_fatura, *self.base.lancamentos, *self.base.recorrencias,
        )):
            QMessageBox.warning(self, "Excluir cartão", "Este cartão tem compras ou pagamentos no histórico.")
            return
        if QMessageBox.question(self, "Excluir cartão", f"Excluir {cartao.nome}?") == QMessageBox.StandardButton.Yes:
            self.ao_salvar(replace(
                self.base, cartoes=[item for item in self.base.cartoes if item.id != cartao.id],
                ciclos_cartao=[item for item in self.base.ciclos_cartao if item.cartao_id != cartao.id],
            ))
