"""Seleção e conferência de dívidas de cartão para renegociação."""

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFormLayout, QLabel, QMessageBox,
                               QPushButton, QStyledItemDelegate, QTreeWidget, QTreeWidgetItem)

from .acordos import criar_acordo, opcoes_acordo, origens_historicas
from .cartoes import compras_e_parcelas
from .formularios import Formulario
from .painel_cartoes import _moeda
from .valores import centavos


class _EditorDeValor(QStyledItemDelegate):
    def createEditor(self, parent, option, index):
        if index.column() == 3 and index.parent().isValid():
            return super().createEditor(parent, option, index)
        return None


def abrir_acordo(janela):
    form = Formulario(janela, "Renegociar dívida de cartão")
    form.resize(960, 650)
    nome = form.texto("Nome do acordo")
    data = form.data("Data do acordo", date.today())
    primeiro = form.data("Primeiro vencimento", date.today())
    quantidade = form.numero("Parcelas mensais", 1, 1, 999)
    juros = form.texto("Juros do acordo (R$)", "0,00")
    encargos = form.texto("Multas e tarifas (R$)", "0,00")
    desconto = form.texto("Desconto (R$)", "0,00")
    filtro_cartao, filtro_mes = QComboBox(), QComboBox()
    form.aviso("No histórico importado, selecione somente despesas que façam parte da negociação de cartão.")
    filtros = QFormLayout()
    filtros.addRow("Cartão", filtro_cartao)
    filtros.addRow("Mês de vencimento", filtro_mes)
    form.layout.addRow(filtros)
    form.aviso("Marque a fatura para incluir todo o saldo em aberto ou expanda para selecionar parcelas específicas.")
    arvore = QTreeWidget()
    arvore.setColumnCount(4)
    arvore.setHeaderLabels(("Fatura ou compra", "Já pago", "Saldo em aberto", "Incluir no acordo (R$)"))
    arvore.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed)
    arvore.setItemDelegate(_EditorDeValor(arvore))
    arvore.setMinimumHeight(225)
    form.layout.addRow(arvore)
    resumo = QLabel()
    form.layout.addRow(resumo)
    origens = {}

    def marcar(_, coluna):
        if coluna == 0 or coluna == 3:
            total = sum(
                centavos_seguro(filho.text(3)) for filho, _ in origens.values()
                if filho.checkState(0) == Qt.CheckState.Checked
            )
            resumo.setText(f"Saldo selecionado: {_moeda(total)}")

    def filtrar():
        for i in range(arvore.topLevelItemCount()):
            item = arvore.topLevelItem(i)
            codigo, mes = item.data(0, Qt.ItemDataRole.UserRole)
            item.setHidden(bool((filtro_cartao.currentData() and filtro_cartao.currentData() != codigo)
                                or (filtro_mes.currentData() and filtro_mes.currentData() != mes)))

    def carregar():
        from .cartoes import ratear_principal

        base = janela.base
        data_acordo = data.date().toPython()
        opcoes = list(opcoes_acordo(base, data_acordo))
        historico = list(origens_historicas(base, data_acordo))
        compras = compras_e_parcelas(base, max(data_acordo, date.today()))[0]
        cartoes = {c.id: c.nome for c in base.cartoes}
        arvore.clear()
        origens.clear()
        filtro_cartao.clear()
        filtro_mes.clear()
        filtro_cartao.addItem("Todos", "")
        filtro_mes.addItem("Todos", "")
        for cartao in sorted({f.cartao_id for f, _ in opcoes}, key=cartoes.get):
            filtro_cartao.addItem(cartoes[cartao], cartao)
        if historico:
            filtro_cartao.addItem("Histórico importado ou vinculado", "historico")
        for mes in sorted({f.vencimento.strftime("%Y-%m") for f, _ in opcoes}
                          | {item.data.strftime("%Y-%m") for item, _ in historico}):
            filtro_mes.addItem(f"{mes[5:]}/{mes[:4]}", mes)
        for fatura, abertos in opcoes:
            if not abertos:
                continue
            pagos = ratear_principal(fatura)
            pai = QTreeWidgetItem(arvore, (
                f"{cartoes[fatura.cartao_id]} · {fatura.vencimento:%d/%m/%Y}",
                _moeda(fatura.principal_pago_centavos), _moeda(fatura.saldo_centavos),
            ))
            pai.setData(0, Qt.ItemDataRole.UserRole, (fatura.cartao_id, fatura.vencimento.strftime("%Y-%m")))
            pai.setFlags(pai.flags() | Qt.ItemFlag.ItemIsAutoTristate | Qt.ItemFlag.ItemIsUserCheckable)
            for parcela in fatura.parcelas:
                saldo = abertos.get(parcela.id)
                if saldo is None:
                    continue
                compra = compras[parcela.compra_id]
                filho = QTreeWidgetItem(pai, (
                    f"{compra.descricao} ({parcela.numero}/{compra.quantidade_parcelas})",
                    _moeda(pagos[parcela.id]), _moeda(saldo), f"{saldo // 100},{saldo % 100:02d}",
                ))
                filho.setFlags(filho.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEditable)
                filho.setCheckState(0, Qt.CheckState.Unchecked)
                origens[parcela.id] = (filho, saldo)
            pai.setCheckState(0, Qt.CheckState.Unchecked)
            incluir = QPushButton("Incluir saldo todo")
            incluir.clicked.connect(lambda _, grupo=pai: incluir_fatura(grupo))
            arvore.setItemWidget(pai, 3, incluir)
        grupos = {}
        for item, saldo in sorted(historico, key=lambda par: par[0].data):
            mes = item.data.strftime("%Y-%m")
            if mes not in grupos:
                pai = QTreeWidgetItem(arvore, (f"Histórico · {mes[5:]}/{mes[:4]}", "", ""))
                pai.setData(0, Qt.ItemDataRole.UserRole, ("historico", mes))
                grupos[mes] = pai
            filho = QTreeWidgetItem(grupos[mes], (
                f"{item.data:%d/%m/%Y} · {item.descricao}",
                _moeda(item.realizado_centavos or 0), _moeda(saldo), f"{saldo // 100},{saldo % 100:02d}",
            ))
            filho.setFlags(filho.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEditable)
            filho.setCheckState(0, Qt.CheckState.Unchecked)
            origens[f"historico:{item.id}"] = (filho, saldo)
        arvore.resizeColumnToContents(0)
        marcar(None, 0)

    def incluir_fatura(grupo):
        for filho, saldo in origens.values():
            if filho.parent() is grupo:
                filho.setText(3, f"{saldo // 100},{saldo % 100:02d}")
        grupo.setCheckState(0, Qt.CheckState.Checked)

    def salvar():
        selecao = {id_parcela: centavos(item.text(3)) for id_parcela, (item, _) in origens.items()
                   if item.checkState(0) == Qt.CheckState.Checked}
        anterior = janela.base
        nova = criar_acordo(
            anterior, nome=nome.text(), data=data.date().toPython(), selecao=selecao,
            juros=centavos(juros.text()), encargos=centavos(encargos.text()), desconto=centavos(desconto.text()),
            quantidade=quantidade.value(), primeiro=primeiro.date().toPython(),
        )
        novas_parcelas = nova.parcelas_acordo[len(anterior.parcelas_acordo):]
        novos_lancamentos = nova.lancamentos[len(anterior.lancamentos):]
        linhas = [
            (f"{item.data:%d/%m/%Y}  {_moeda(p.total_centavos)}  "
             f"(principal {_moeda(p.principal_centavos)}, juros {_moeda(p.juros_centavos)}, "
             f"encargos {_moeda(p.encargos_centavos)}, desconto {_moeda(p.desconto_centavos)})")
            for item, p in zip(novos_lancamentos, novas_parcelas, strict=True)
        ]
        confirmacao = QMessageBox(form)
        confirmacao.setWindowTitle("Conferir renegociação")
        confirmacao.setTextFormat(Qt.TextFormat.PlainText)
        confirmacao.setText(
            f"Saldo antigo incluído: {_moeda(sum(selecao.values()))}\n"
            f"Total do acordo: {_moeda(sum(p.total_centavos for p in novas_parcelas))}\n"
            f"Juros: {_moeda(sum(p.juros_centavos for p in novas_parcelas))}\n"
            f"Encargos: {_moeda(sum(p.encargos_centavos for p in novas_parcelas))}\n"
            f"Desconto: {_moeda(sum(p.desconto_centavos for p in novas_parcelas))}\n"
            f"Parcelas: {len(novas_parcelas)}"
        )
        selecionadas = [
            f"{item.parent().text(0)} · {item.text(0)} · {_moeda(selecao[id_parcela])}"
            for id_parcela, (item, _) in origens.items() if id_parcela in selecao
        ]
        confirmacao.setDetailedText("\n".join(("Dívidas incluídas", *selecionadas, "", "Novas parcelas", *linhas)))
        confirmacao.setStandardButtons(QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Cancel)
        confirmacao.setDefaultButton(QMessageBox.StandardButton.Cancel)
        if confirmacao.exec() != QMessageBox.StandardButton.Save:
            return False
        if janela.base is not anterior:
            raise ValueError("Os dados mudaram durante a conferência. Revise a seleção e tente novamente.")
        if janela._gravar_base(nova):
            janela._ir_para_data(primeiro.date().toPython())
            return True
        return False

    filtro_cartao.currentIndexChanged.connect(filtrar)
    filtro_mes.currentIndexChanged.connect(filtrar)
    data.dateChanged.connect(carregar)
    arvore.itemChanged.connect(marcar)
    carregar()
    form.executar(salvar)


def centavos_seguro(texto):
    try:
        return centavos(texto)
    except ValueError:
        return 0


def mostrar_acordos(janela, item):
    if item is None:
        return
    ids = {v.acordo_id for v in janela.base.vinculos_acordo
           if v.parcela_id in (item.id, f"historico:{item.id}") and v.coberto_centavos}
    if item.origem.startswith("acordo:"):
        ids.add(item.origem.removeprefix("acordo:"))
    if not ids:
        return
    msg = QMessageBox(janela)
    msg.setWindowTitle("Acordo de renegociação")
    msg.setTextFormat(Qt.TextFormat.PlainText)
    lancamentos = {registro.id: registro for registro in janela.base.lancamentos}
    antigas = {parcela.id: parcela for parcela in janela.base.parcelas}
    compras = {compra.id: compra for compra in janela.base.compras}
    resumo = []
    detalhes = []
    for acordo in sorted(ids):
        parcelas = [p for p in janela.base.parcelas_acordo if p.acordo_id == acordo]
        parcelas.sort(key=lambda p: lancamentos[p.id].data)
        if not parcelas:
            continue
        nome = lancamentos[parcelas[0].id].descricao.rsplit(" (", 1)[0]
        resumo.append(
            f"{nome} · {len(parcelas)} parcelas · {_moeda(sum(p.total_centavos for p in parcelas))}\n"
            f"Principal {_moeda(sum(p.principal_centavos for p in parcelas))} · "
            f"Juros {_moeda(sum(p.juros_centavos for p in parcelas))}"
        )
        detalhes.extend((nome, "Dívidas incluídas"))
        for vinculo in janela.base.vinculos_acordo:
            if vinculo.acordo_id == acordo and vinculo.coberto_centavos:
                if vinculo.parcela_id.startswith("historico:"):
                    registro = lancamentos[vinculo.parcela_id.removeprefix("historico:")]
                    detalhes.append(f"{registro.data:%d/%m/%Y} · {registro.descricao} · {_moeda(vinculo.coberto_centavos)}")
                    continue
                original = antigas[vinculo.parcela_id]
                detalhes.append(
                    f"{original.vencimento:%d/%m/%Y} · {compras[original.compra_id].descricao} · "
                    f"{_moeda(vinculo.coberto_centavos)}"
                )
        detalhes.append("Novas parcelas")
        for parcela in parcelas:
            registro = lancamentos[parcela.id]
            detalhes.append(
                f"{registro.data:%d/%m/%Y} · {_moeda(parcela.total_centavos)} · "
                f"principal {_moeda(parcela.principal_centavos)} · juros {_moeda(parcela.juros_centavos)} · "
                f"encargos {_moeda(parcela.encargos_centavos)} · desconto {_moeda(parcela.desconto_centavos)}"
            )
    msg.setText("\n\n".join(resumo))
    msg.setDetailedText("\n".join(detalhes))
    msg.exec()
