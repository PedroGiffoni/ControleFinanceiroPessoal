"""Lançamentos, recorrências e apuração do caixa em centavos inteiros."""

from calendar import monthrange
from dataclasses import dataclass, replace
from datetime import date, timedelta
from uuid import uuid4

from .dados import Base, Lancamento


@dataclass(frozen=True)
class Recorrencia:
    id: str
    tipo: str
    descricao: str
    inicio: date
    dia: int
    valor_centavos: int
    categoria: str = ""
    essencial: bool | None = None
    tags: str = ""
    forma: str = ""
    fim: date | None = None
    serie_id: str = ""
    cartao_id: str = ""


@dataclass(frozen=True)
class ResumoMes:
    saldo_abertura: int | None
    saldo_disponivel: int | None
    projecao: int | None
    entradas_realizadas: int
    saidas_realizadas: int
    entradas_pendentes: int
    saidas_pendentes: int
    baixas_sem_data: int


def _validar_valor(valor: int, *, aceita_zero: bool = False) -> None:
    if type(valor) is not int or valor < 0 or (valor == 0 and not aceita_zero):
        raise ValueError("Informe um valor válido em centavos.")


def _validar_lancamento(
    tipo: str, descricao: str, vencimento: date, valor: int | None, essencial: bool | None,
) -> None:
    if tipo not in {"Receita", "Despesa"}:
        raise ValueError("Selecione receita ou despesa.")
    if not isinstance(descricao, str) or not descricao.strip():
        raise ValueError("Informe a descrição.")
    if type(vencimento) is not date:
        raise ValueError("Informe uma data válida.")
    if valor is not None:
        _validar_valor(valor)
    if tipo == "Despesa" and type(essencial) is not bool:
        raise ValueError("Classifique a despesa como essencial ou não essencial.")


def adicionar_lancamento(
    base: Base, *, tipo: str, descricao: str, data: date, valor_centavos: int,
    categoria: str = "", essencial: bool | None = None, tags: str = "", forma: str = "",
    data_compra: date | None = None, conta_id: str = "",
) -> Lancamento:
    _validar_valor(valor_centavos)
    _validar_lancamento(tipo, descricao, data, valor_centavos, essencial)
    if data_compra is not None and type(data_compra) is not date:
        raise ValueError("Informe uma data de compra válida.")
    lancamento = Lancamento(
        uuid4().hex, tipo, descricao.strip(), data, valor_centavos, None, "Previsto",
        categoria=categoria, essencial=essencial, tags=tags, forma=forma, data_compra=data_compra, conta_id=conta_id,
    )
    base.lancamentos.append(lancamento)
    return lancamento


def _serie(regra: Recorrencia) -> str:
    return regra.serie_id or regra.id


def _vencimento(regra: Recorrencia, ano: int, mes: int) -> date | None:
    vencimento = date(ano, mes, min(regra.dia, monthrange(ano, mes)[1]))
    if regra.inicio <= vencimento and (regra.fim is None or vencimento < regra.fim):
        return vencimento
    return None


def _ocorrencia(regra: Recorrencia, vencimento: date) -> Lancamento:
    serie_id = _serie(regra)
    return Lancamento(
        f"{serie_id}:{vencimento.year:04d}-{vencimento.month:02d}", regra.tipo, regra.descricao,
        vencimento, regra.valor_centavos, None, "Previsto", categoria=regra.categoria,
        essencial=regra.essencial, tags=regra.tags, forma=regra.forma, recorrencia_id=serie_id,
    )


def _regra_no_mes(base: Base, serie_id: str, ano: int, mes: int) -> tuple[Recorrencia, date]:
    for regra in base.recorrencias:
        if _serie(regra) == serie_id:
            vencimento = _vencimento(regra, ano, mes)
            if vencimento is not None:
                return regra, vencimento
    raise ValueError("A recorrência não está vigente no mês selecionado.")


def _buscar_lancamento(base: Base, id: str) -> Lancamento:
    for registro in base.lancamentos:
        if registro.id == id:
            return registro

    serie_id, separador, mes_iso = id.rpartition(":")
    if separador:
        try:
            periodo = date.fromisoformat(f"{mes_iso}-01")
        except ValueError:
            pass
        else:
            regra, vencimento = _regra_no_mes(base, serie_id, periodo.year, periodo.month)
            return _ocorrencia(regra, vencimento)
    raise ValueError("Lançamento não encontrado.")


def _salvar_lancamento(base: Base, lancamento: Lancamento) -> Lancamento:
    for indice, anterior in enumerate(base.lancamentos):
        if anterior.id == lancamento.id:
            base.lancamentos[indice] = lancamento
            break
    else:
        base.lancamentos.append(lancamento)
    return lancamento


def pode_excluir_lancamento(base: Base, item: Lancamento) -> bool:
    return (
        not item.recorrencia_id
        and not item.renegociado_centavos
        and not item.origem.startswith(("acordo:", "estorno:"))
        and any(registro == item for registro in base.lancamentos)
        and not any(registro.origem == f"estorno:{item.id}" for registro in base.lancamentos)
        and not any(vinculo.parcela_id == item.id for vinculo in base.vinculos_acordo)
    )


def editar_lancamento(base: Base, id: str, **mudancas) -> Lancamento:
    editaveis = {
        "tipo", "descricao", "data", "previsto_centavos", "categoria", "essencial", "tags",
        "forma", "data_compra", "cancelado", "cartao_id", "conta_id",
    }
    if mudancas.keys() - editaveis:
        raise ValueError("Os campos informados não podem ser editados neste lançamento.")
    anterior = _buscar_lancamento(base, id)
    if anterior.renegociado_centavos and any(
            campo in mudancas and mudancas[campo] != getattr(anterior, campo)
            for campo in ("previsto_centavos", "tipo", "data", "cancelado")):
        raise ValueError("O valor, o vencimento e a situação do lançamento original fazem parte de um acordo.")
    if anterior.origem.startswith("acordo:") and any(
        campo in mudancas and mudancas[campo] != getattr(anterior, campo)
        for campo in ("previsto_centavos", "tipo", "cancelado")
    ):
        raise ValueError("O valor previsto, o tipo e a situação da parcela fazem parte do acordo.")
    atualizado = replace(anterior, **mudancas)
    if atualizado.previsto_centavos is None and atualizado.realizado_centavos is None:
        raise ValueError("Informe o valor previsto do lançamento.")
    essencial = atualizado.essencial
    if anterior.origem and anterior.essencial is None and "essencial" not in mudancas:
        # A classificação de registros legados pode ser completada depois da migração.
        essencial = False
    _validar_lancamento(
        atualizado.tipo, atualizado.descricao, atualizado.data, atualizado.previsto_centavos, essencial,
    )
    if atualizado.data_compra is not None and type(atualizado.data_compra) is not date:
        raise ValueError("Informe uma data de compra válida.")
    if anterior.realizado_centavos is not None and (
        atualizado.tipo != anterior.tipo or atualizado.cancelado
    ):
        raise ValueError("Um lançamento com baixa exige estorno para reverter o movimento.")
    status = "Cancelado" if atualizado.cancelado else atualizado.status
    if anterior.cancelado and not atualizado.cancelado:
        status = "Previsto"
    return _salvar_lancamento(base, replace(atualizado, descricao=atualizado.descricao.strip(), status=status))


def registrar_baixa(
    base: Base, id: str, data: date, valor_centavos: int, motivo: str = "", juros_centavos: int = 0,
) -> Lancamento:
    lancamento = _buscar_lancamento(base, id)
    if lancamento.cancelado or lancamento.data_baixa is not None:
        raise ValueError("O lançamento está cancelado ou já tem uma baixa confirmada.")
    if lancamento.renegociado_centavos and (
            lancamento.realizado_centavos is not None
            or not 0 < valor_centavos <= (lancamento.previsto_liquido_centavos or 0)):
        raise ValueError("A baixa deve corresponder ao saldo fora do acordo. Consulte o histórico da negociação.")
    if type(data) is not date:
        raise ValueError("Informe uma data de baixa válida.")
    _validar_valor(valor_centavos, aceita_zero=True)
    acordo = next((item for item in base.parcelas_acordo if item.id == id), None)
    if acordo is not None:
        juros_centavos = juros_da_parcela(acordo, valor_centavos)
    _validar_valor(juros_centavos, aceita_zero=True)
    if juros_centavos > valor_centavos or (juros_centavos and lancamento.tipo != "Despesa"):
        raise ValueError("Os juros devem fazer parte do valor pago de uma despesa.")
    referencia = lancamento.realizado_centavos
    if referencia is None:
        referencia = lancamento.previsto_centavos
    motivo = motivo.strip()
    if (referencia != valor_centavos or (juros_centavos and acordo is None)) and not motivo:
        raise ValueError("Informe o motivo do ajuste ou dos juros na baixa.")
    return _salvar_lancamento(base, replace(
        lancamento, data_baixa=data, realizado_centavos=valor_centavos, motivo=motivo,
        juros_centavos=juros_centavos, status="Recebido" if lancamento.tipo == "Receita" else "Pago",
    ))


def juros_da_parcela(parcela, valor_centavos: int) -> int:
    valor = min(valor_centavos, parcela.total_centavos)
    if valor == parcela.total_centavos:
        return parcela.juros_centavos
    juros, resto = divmod(valor * parcela.juros_centavos, parcela.total_centavos)
    return min(valor, juros + (2 * resto >= parcela.total_centavos))


def cancelar_baixa(base: Base, id: str) -> Lancamento:
    lancamento = _buscar_lancamento(base, id)
    if lancamento.cancelado or lancamento.realizado_centavos is None:
        raise ValueError("Selecione um lançamento com valor realizado.")
    if lancamento.origem.startswith("estorno:"):
        raise ValueError("Esta baixa corresponde a um estorno já registrado.")
    if any(item.origem == f"estorno:{id}" and not item.cancelado for item in base.lancamentos):
        raise ValueError("A baixa tem estornos vinculados e não pode ser cancelada por esta opção.")
    previsto = lancamento.previsto_centavos
    if previsto is None:
        previsto = lancamento.realizado_centavos
    return _salvar_lancamento(base, replace(
        lancamento, previsto_centavos=previsto, realizado_centavos=None,
        data_baixa=None, juros_centavos=0, motivo="", status="Previsto",
    ))


def registrar_estorno(base: Base, id: str, data: date, valor_centavos: int, motivo: str) -> Lancamento:
    lancamento = _buscar_lancamento(base, id)
    if lancamento.tipo != "Despesa" or lancamento.data_baixa is None:
        raise ValueError("O estorno exige uma despesa com baixa confirmada.")
    if type(data) is not date or data < lancamento.data_baixa or not motivo.strip():
        raise ValueError("Informe o motivo e uma data de estorno a partir da baixa original.")
    _validar_valor(valor_centavos)
    origem = f"estorno:{id}"
    estornado = sum(
        registro.realizado_centavos or 0 for registro in base.lancamentos if registro.origem == origem
    )
    if valor_centavos + estornado > (lancamento.realizado_centavos or 0):
        raise ValueError("O total de estornos excede o valor da baixa original.")
    estorno = Lancamento(
        uuid4().hex, "Receita", f"Estorno de {lancamento.descricao}", data,
        valor_centavos, valor_centavos, "Recebido", origem=origem, data_baixa=data,
        categoria=lancamento.categoria, tags=lancamento.tags, forma=lancamento.forma, motivo=motivo.strip(),
    )
    base.lancamentos.append(estorno)
    return estorno


def adicionar_recorrencia(base: Base, recorrencia: Recorrencia) -> Recorrencia:
    _validar_lancamento(
        recorrencia.tipo, recorrencia.descricao, recorrencia.inicio,
        recorrencia.valor_centavos, recorrencia.essencial,
    )
    if type(recorrencia.dia) is not int or not 1 <= recorrencia.dia <= 31:
        raise ValueError("Escolha um dia mensal entre 1 e 31.")
    if recorrencia.cartao_id and (
        recorrencia.tipo != "Despesa" or not any(c.id == recorrencia.cartao_id for c in base.cartoes)
    ):
        raise ValueError("Selecione um cartão cadastrado para a despesa recorrente.")
    if recorrencia.fim is not None and (type(recorrencia.fim) is not date or recorrencia.fim <= recorrencia.inicio):
        raise ValueError("O fim da recorrência precisa ser posterior ao início.")
    nova = replace(
        recorrencia, id=recorrencia.id or uuid4().hex, descricao=recorrencia.descricao.strip(),
    )
    if any(regra.id == nova.id or _serie(regra) == _serie(nova) for regra in base.recorrencias):
        raise ValueError("Já existe uma recorrência com esse identificador.")
    base.recorrencias.append(nova)
    return nova


def _encerrar_vigencias(base: Base, serie_id: str, corte: date) -> None:
    regras = []
    for regra in base.recorrencias:
        if _serie(regra) != serie_id:
            regras.append(regra)
        elif regra.inicio < corte:
            limite = min(regra.fim, corte) if regra.fim is not None else corte
            regras.append(replace(regra, fim=limite))
    base.recorrencias[:] = regras


def alterar_recorrencia(
    base: Base, serie_id: str, ano: int, mes: int, valor_centavos: int, seguintes: bool = False,
) -> None:
    _validar_valor(valor_centavos)
    regra, vencimento = _regra_no_mes(base, serie_id, ano, mes)
    if regra.cartao_id and not seguintes:
        raise ValueError("Para mudar o valor da assinatura no cartão, escolha esta e as próximas cobranças.")
    if regra.cartao_id:
        corte = max(date(ano, mes, 1), regra.inicio)
        ultima = max((r for r in base.recorrencias if _serie(r) == serie_id), key=lambda r: r.inicio)
        _encerrar_vigencias(base, serie_id, corte)
        base.recorrencias.append(replace(regra, id=uuid4().hex, serie_id=serie_id, inicio=corte,
                                         fim=ultima.fim, valor_centavos=valor_centavos))
        return
    ocorrencia = _buscar_lancamento(base, _ocorrencia(regra, vencimento).id)
    if ocorrencia.realizado_centavos is None and not ocorrencia.cancelado:
        _salvar_lancamento(base, replace(ocorrencia, previsto_centavos=valor_centavos))
    elif not seguintes:
        raise ValueError("A ocorrência selecionada já foi baixada ou cancelada.")
    if seguintes:
        corte = max(date(ano, mes, 1), regra.inicio)
        ultima = max((r for r in base.recorrencias if _serie(r) == serie_id), key=lambda r: r.inicio)
        _encerrar_vigencias(base, serie_id, corte)
        base.recorrencias.append(replace(
            regra, id=uuid4().hex, serie_id=serie_id, inicio=corte, fim=ultima.fim,
            valor_centavos=valor_centavos,
        ))
        mes_iso = corte.strftime("%Y-%m")
        for indice, registro in enumerate(base.lancamentos):
            if (registro.recorrencia_id == serie_id and registro.id.rpartition(":")[2] >= mes_iso
                    and registro.realizado_centavos is None and not registro.cancelado):
                base.lancamentos[indice] = replace(registro, previsto_centavos=valor_centavos)


def cancelar_recorrencia(base: Base, serie_id: str, ano: int, mes: int) -> None:
    corte = date(ano, mes, 1)
    if not any(_serie(regra) == serie_id and (regra.fim is None or corte < regra.fim) for regra in base.recorrencias):
        raise ValueError("A recorrência não está vigente no mês selecionado nem nos seguintes.")
    _encerrar_vigencias(base, serie_id, corte)
    mes_iso = corte.strftime("%Y-%m")
    for indice, registro in enumerate(base.lancamentos):
        if (registro.recorrencia_id == serie_id and registro.id.rpartition(":")[2] >= mes_iso
                and registro.realizado_centavos is None):
            base.lancamentos[indice] = replace(registro, cancelado=True, status="Cancelado")


def _lancamentos_proprios(base: Base, inicio: date, fim: date) -> list[Lancamento]:
    resultados = [registro for registro in base.lancamentos if inicio <= registro.data <= fim]
    ids = {registro.id for registro in base.lancamentos}
    primeiro_mes = inicio.year * 12 + inicio.month - 1
    ultimo_mes = fim.year * 12 + fim.month - 1
    for regra in base.recorrencias:
        if regra.cartao_id:
            continue
        primeiro = max(primeiro_mes, regra.inicio.year * 12 + regra.inicio.month - 1)
        ultimo = min(ultimo_mes, regra.fim.year * 12 + regra.fim.month - 1) if regra.fim else ultimo_mes
        for indice in range(primeiro, ultimo + 1):
            ano, mes = divmod(indice, 12)
            vencimento = _vencimento(regra, ano, mes + 1)
            if vencimento is not None and inicio <= vencimento <= fim:
                registro = _ocorrencia(regra, vencimento)
                if registro.id not in ids:
                    resultados.append(registro)
                    ids.add(registro.id)
    return resultados


def lancamentos_do_periodo(base: Base, inicio: date, fim: date) -> list[Lancamento]:
    from .cartoes import lancamentos_cartao

    if fim < inicio:
        raise ValueError("O final do período deve ser igual ou posterior ao início.")
    registros = _lancamentos_proprios(base, inicio, fim)
    registros.extend(registro for registro in lancamentos_cartao(base, horizonte=fim) if inicio <= registro.data <= fim)
    return sorted(registros, key=lambda registro: (registro.data, registro.id))


def _pendente(registro: Lancamento, corte: date) -> int:
    if registro.cancelado:
        return 0
    if registro.realizado_centavos is None or (registro.data_baixa is not None and registro.data_baixa > corte):
        return registro.previsto_liquido_centavos or 0
    if registro.renegociado_centavos:
        return max(0, (registro.previsto_liquido_centavos or 0) - (registro.realizado_centavos or 0))
    return 0


def lancamentos_mes(base: Base, ano: int, mes: int, hoje: date | None = None) -> list[Lancamento]:
    """Retorna os registros do mês e os vencidos ainda pendentes com a data original."""
    from .cartoes import lancamentos_cartao

    inicio = date(ano, mes, 1)
    fim = date(ano, mes, monthrange(ano, mes)[1])
    corte = hoje or date.today()
    registros = [
        registro for registro in _lancamentos_proprios(base, date.min, fim)
        if inicio <= registro.data or _pendente(registro, corte)
    ]
    for registro in lancamentos_cartao(base, ate=corte, horizonte=fim):
        if registro.data <= fim and (
            inicio <= registro.data or (registro.previsto_liquido_centavos or 0) > (registro.realizado_centavos or 0)
        ):
            registros.append(registro)
    return sorted(registros, key=lambda registro: (registro.data, registro.id))


def _movimentos(base: Base) -> list[tuple[date, int, int, int]]:
    from .cartoes import baixas_cartao

    movimentos = []
    for registro in base.lancamentos:
        if not registro.cancelado and registro.data_baixa is not None and registro.realizado_centavos is not None:
            valor = registro.realizado_centavos
            entrada, saida = (valor, 0) if registro.tipo == "Receita" else (0, valor)
            movimentos.append((registro.data_baixa, entrada, saida, registro.juros_centavos))
    movimentos.extend((data, 0, valor, juros) for data, valor, juros in baixas_cartao(base))
    return movimentos


def juros_do_periodo(base: Base, inicio: date, fim: date) -> int:
    return sum(juros for dia, _, _, juros in _movimentos(base) if inicio <= dia <= fim)


def movimentos_do_periodo(base: Base, inicio: date, fim: date) -> list[tuple[date, int, int, int]]:
    """Devolve as baixas por data efetiva, com entradas, saídas e juros em centavos."""
    if fim < inicio:
        raise ValueError("O final do período deve ser igual ou posterior ao início.")
    return sorted(movimento for movimento in _movimentos(base) if inicio <= movimento[0] <= fim)


def pendencias_gerais(base: Base, hoje: date | None = None) -> tuple[int, int]:
    from .cartoes import lancamentos_cartao

    corte = hoje or date.today()
    fim_mes = corte.replace(day=monthrange(corte.year, corte.month)[1])
    totais = {"Receita": 0, "Despesa": 0}
    for item in _lancamentos_proprios(base, date.min, fim_mes):
        totais[item.tipo] += _pendente(item, corte)
    for item in base.lancamentos:
        if item.data > fim_mes:
            totais[item.tipo] += _pendente(item, corte)
    totais["Despesa"] += sum(
        max(0, (item.previsto_liquido_centavos or 0) - (item.realizado_centavos or 0))
        for item in lancamentos_cartao(base, ate=corte) if not item.cancelado
    )
    return totais["Receita"], totais["Despesa"]


def resumo_mes(base: Base, ano: int, mes: int, hoje: date | None = None, *, ate: date | None = None) -> ResumoMes:
    from .cartoes import lancamentos_cartao

    inicio = date(ano, mes, 1)
    fim = ate or date(ano, mes, monthrange(ano, mes)[1])
    corte = min(hoje or date.today(), fim)
    movimentos = _movimentos(base)
    entradas = sum(entrada for dia, entrada, _, _ in movimentos if inicio <= dia <= corte)
    saidas = sum(saida for dia, _, saida, _ in movimentos if inicio <= dia <= corte)
    pendentes = {"Receita": 0, "Despesa": 0}
    baixas_sem_data = 0
    for registro in _lancamentos_proprios(base, date.min, fim):
        pendentes[registro.tipo] += _pendente(registro, corte)
        if not registro.cancelado and registro.realizado_centavos is not None and registro.data_baixa is None:
            baixas_sem_data += 1
    for registro in lancamentos_cartao(base, ate=corte, horizonte=fim):
        if not registro.cancelado and registro.data <= fim:
            pendentes["Despesa"] += max(0, (registro.previsto_liquido_centavos or 0) - (registro.realizado_centavos or 0))

    saldo_abertura = saldo_disponivel = projecao = None
    abertura = base.abertura
    if abertura is not None:
        movimentos.extend(
            (item.data, item.valor_centavos, 0, 0) if item.tipo == "Resgate"
            else (item.data, 0, item.valor_centavos, 0)
            for item in base.investimentos
        )
        if abertura.data <= inicio:
            saldo_abertura = abertura.saldo_centavos + sum(
                entrada - saida for dia, entrada, saida, _ in movimentos if abertura.data <= dia < inicio and dia <= corte
            )
        if abertura.data <= corte:
            saldo_disponivel = abertura.saldo_centavos + sum(
                entrada - saida for dia, entrada, saida, _ in movimentos if abertura.data <= dia <= corte
            )
            projecao = saldo_disponivel + pendentes["Receita"] - pendentes["Despesa"]
    return ResumoMes(
        saldo_abertura, saldo_disponivel, projecao, entradas, saidas,
        pendentes["Receita"], pendentes["Despesa"], baixas_sem_data,
    )
