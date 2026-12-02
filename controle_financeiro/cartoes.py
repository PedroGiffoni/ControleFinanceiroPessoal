"""Ciclos de cartão, parcelas e baixas de faturas em centavos."""

from __future__ import annotations

from calendar import monthrange
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date
from typing import TYPE_CHECKING
from uuid import uuid4

if TYPE_CHECKING:
    from .acordos import VinculoAcordo
    from .dados import Base, Lancamento


@dataclass(frozen=True)
class Cartao:
    id: str
    nome: str
    dia_fechamento: int
    dia_vencimento: int


@dataclass(frozen=True)
class CicloCartao:
    cartao_id: str
    inicio: date
    dia_fechamento: int
    dia_vencimento: int


@dataclass(frozen=True)
class CompraCartao:
    id: str
    cartao_id: str
    descricao: str
    data_compra: date
    valor_centavos: int
    quantidade_parcelas: int
    categoria: str = ""
    essencial: bool | None = None
    tags: str = ""


@dataclass(frozen=True)
class ParcelaCartao:
    id: str
    compra_id: str
    numero: int
    valor_centavos: int
    vencimento: date


@dataclass(frozen=True)
class PagamentoFatura:
    id: str
    cartao_id: str
    vencimento: date
    data_pagamento: date
    principal_centavos: int
    juros_centavos: int = 0
    multa_centavos: int = 0
    desconto_centavos: int = 0
    motivo: str = ""
    parcela_id: str = ""

    @property
    def total_centavos(self) -> int:
        return self.principal_centavos + self.juros_centavos + self.multa_centavos - self.desconto_centavos


@dataclass(frozen=True)
class Fatura:
    cartao_id: str
    vencimento: date
    parcelas: tuple[ParcelaCartao, ...]
    pagamentos: tuple[PagamentoFatura, ...]
    vinculos: tuple[VinculoAcordo, ...] = ()

    @property
    def coberturas(self) -> dict[str, int]:
        resultado = defaultdict(int)
        for item in self.vinculos:
            resultado[item.parcela_id] += item.coberto_centavos
        return dict(resultado)

    @property
    def total_centavos(self) -> int:
        return sum(parcela.valor_centavos for parcela in self.parcelas)

    @property
    def principal_pago_centavos(self) -> int:
        return sum(pagamento.principal_centavos for pagamento in self.pagamentos)

    @property
    def saldo_centavos(self) -> int:
        return max(0, self.total_centavos - self.principal_pago_centavos - sum(self.coberturas.values()))

    @property
    def credito_centavos(self) -> int:
        return max(0, self.principal_pago_centavos - self.total_centavos)

    @property
    def status(self) -> str:
        if self.vinculos:
            return "Parcialmente renegociada" if self.saldo_centavos else "Renegociada"
        if self.saldo_centavos == 0:
            return "Pago"
        if self.principal_pago_centavos:
            return "Em fatura parcialmente paga"
        return "A pagar"

    def saldo_parcela(self, parcela: ParcelaCartao) -> int:
        return parcela.valor_centavos - ratear_principal(self)[parcela.id] - self.coberturas.get(parcela.id, 0)


def _mes(data: date, meses: int, dia: int) -> date:
    indice = data.year * 12 + data.month - 1 + meses
    ano, mes = divmod(indice, 12)
    mes += 1
    return date(ano, mes, min(dia, monthrange(ano, mes)[1]))


def primeiro_vencimento(cartao: Cartao, dia_compra: date) -> date:
    fechamento = _mes(dia_compra, 0, cartao.dia_fechamento)
    meses = int(dia_compra > fechamento) + int(cartao.dia_vencimento <= cartao.dia_fechamento)
    return _mes(dia_compra, meses, cartao.dia_vencimento)


def cartao_na_data(base: Base, cartao: Cartao, data_compra: date) -> Cartao:
    regra = max((item for item in base.ciclos_cartao
                 if item.cartao_id == cartao.id and item.inicio <= data_compra),
                key=lambda item: item.inicio, default=None)
    if regra is None:
        return cartao
    return replace(cartao, dia_fechamento=regra.dia_fechamento, dia_vencimento=regra.dia_vencimento)


def salvar_cartao(base: Base, nome: str, dia_fechamento: int, dia_vencimento: int, *,
                  id: str = "", inicio: date | None = None) -> Base:
    nome = nome.strip()
    if not nome:
        raise ValueError("Informe o nome do cartão.")
    if not (1 <= dia_fechamento <= 31 and 1 <= dia_vencimento <= 31):
        raise ValueError("Use dias de fechamento e vencimento entre 1 e 31.")
    if any(cartao.nome.casefold() == nome.casefold() and cartao.id != id for cartao in base.cartoes):
        raise ValueError("Já existe um cartão com esse nome.")
    cartao = Cartao(id or uuid4().hex, nome, dia_fechamento, dia_vencimento)
    if id:
        anterior = _buscar(base.cartoes, id, "Cartão")
        if inicio is not None:
            inicio = inicio.replace(day=1)
            vigente = cartao_na_data(base, anterior, inicio)
            ciclos = base.ciclos_cartao
            dias = (dia_fechamento, dia_vencimento)
            if dias != (vigente.dia_fechamento, vigente.dia_vencimento):
                ciclos = [item for item in ciclos if (item.cartao_id, item.inicio) != (id, inicio)]
                ciclos.append(CicloCartao(id, inicio, *dias))
            cartao = replace(anterior, nome=nome)
            return replace(base, ciclos_cartao=ciclos,
                           cartoes=[cartao if item.id == id else item for item in base.cartoes])
        return replace(base, cartoes=[cartao if item.id == id else item for item in base.cartoes])
    return replace(base, cartoes=[*base.cartoes, cartao])


def _buscar(itens, id: str, nome: str):
    for item in itens:
        if item.id == id:
            return item
    raise ValueError(f"{nome} não encontrado.")


def registrar_compra(
    base: Base,
    *,
    cartao_id: str,
    descricao: str,
    data_compra: date,
    valor_centavos: int,
    quantidade_parcelas: int,
    categoria: str = "",
    essencial: bool | None = None,
    tags: str = "",
    compra_id: str = "",
) -> Base:
    cartao = cartao_na_data(base, _buscar(base.cartoes, cartao_id, "Cartão"), data_compra)
    descricao = descricao.strip()
    if not descricao:
        raise ValueError("Informe a descrição da compra.")
    if valor_centavos <= 0 or not 1 <= quantidade_parcelas <= valor_centavos:
        raise ValueError("Informe um valor positivo de pelo menos R$ 0,01 por parcela.")
    compra = CompraCartao(
        compra_id or uuid4().hex, cartao_id, descricao, data_compra, valor_centavos,
        quantidade_parcelas, categoria.strip(), essencial, tags.strip(),
    )
    valor, resto = divmod(valor_centavos, quantidade_parcelas)
    primeiro = primeiro_vencimento(cartao, data_compra)
    parcelas = [
        ParcelaCartao(
            uuid4().hex, compra.id, indice + 1, valor + (indice < resto),
            _mes(primeiro, indice, cartao.dia_vencimento),
        )
        for indice in range(quantidade_parcelas)
    ]
    return replace(base, compras=[*base.compras, compra], parcelas=[*base.parcelas, *parcelas])


def serie_assinatura(compra_id: str) -> str:
    return compra_id.removeprefix("assinatura:").rpartition(":")[0] if compra_id.startswith("assinatura:") else ""


def compras_e_parcelas(base: Base, horizonte: date | None = None):
    from .fluxo import _serie, _vencimento

    horizonte = horizonte or _mes(date.today(), 2, 31)
    compras = {item.id: item for item in base.compras}
    parcelas = list(base.parcelas)
    cartoes = {item.id: item for item in base.cartoes}
    for regra in base.recorrencias:
        cartao = cartoes.get(regra.cartao_id)
        if cartao is None:
            continue
        mes = regra.inicio.replace(day=1)
        while mes <= horizonte and (regra.fim is None or mes < regra.fim):
            cobranca = _vencimento(regra, mes.year, mes.month)
            identificador = f"assinatura:{_serie(regra)}:{mes:%Y-%m}"
            if cobranca is not None and identificador not in compras:
                vencimento = primeiro_vencimento(cartao_na_data(base, cartao, cobranca), cobranca)
                compras[identificador] = CompraCartao(
                    identificador, cartao.id, regra.descricao, cobranca, regra.valor_centavos, 1,
                    regra.categoria, regra.essencial, regra.tags,
                )
                parcelas.append(ParcelaCartao(identificador, identificador, 1, regra.valor_centavos, vencimento))
            if (mes.year, mes.month) == (horizonte.year, horizonte.month):
                break
            mes = _mes(mes, 1, 1)
    return compras, parcelas


def faturas(base: Base, *, ate: date | None = None, horizonte: date | None = None) -> list[Fatura]:
    compras, parcelas_base = compras_e_parcelas(base, horizonte)
    parcelas = defaultdict(list)
    pagamentos = defaultdict(list)
    chaves = {}
    vinculos = defaultdict(list)
    for parcela in parcelas_base:
        chave = (compras[parcela.compra_id].cartao_id, parcela.vencimento)
        chaves[parcela.id] = chave
        parcelas[chave].append(parcela)
    for item in base.vinculos_acordo:
        if item.parcela_id in chaves and (ate is None or item.data <= ate):
            vinculos[chaves[item.parcela_id]].append(item)
    for pagamento in base.pagamentos_fatura:
        if ate is None or pagamento.data_pagamento <= ate:
            pagamentos[pagamento.cartao_id, pagamento.vencimento].append(pagamento)
    return [
        Fatura(cartao_id, vencimento, tuple(parcelas[cartao_id, vencimento]), tuple(pagamentos[cartao_id, vencimento]),
               tuple(vinculos[cartao_id, vencimento]))
        for cartao_id, vencimento in sorted(parcelas.keys() | pagamentos.keys(), key=lambda chave: chave[::-1])
    ]


def registrar_pagamento(
    base: Base,
    *,
    cartao_id: str,
    vencimento: date,
    data_pagamento: date,
    principal_centavos: int,
    juros_centavos: int = 0,
    multa_centavos: int = 0,
    desconto_centavos: int = 0,
    motivo: str = "",
    parcela_id: str = "",
) -> Base:
    fatura = next(
        (fatura for fatura in faturas(base, horizonte=vencimento)
         if fatura.cartao_id == cartao_id and fatura.vencimento == vencimento),
        None,
    )
    if fatura is None:
        raise ValueError("Selecione uma fatura com parcelas.")
    if fatura.vinculos and data_pagamento < max(item.data for item in fatura.vinculos):
        raise ValueError("A baixa do saldo restante deve ter data a partir da renegociação.")
    if principal_centavos <= 0:
        raise ValueError("Informe o valor do principal baixado.")
    if parcela_id:
        parcela = _buscar(fatura.parcelas, parcela_id, "Parcela da fatura")
        if principal_centavos > fatura.saldo_parcela(parcela):
            raise ValueError("O principal supera o saldo da parcela.")
    if principal_centavos > fatura.saldo_centavos:
        raise ValueError("O principal supera o saldo da fatura. Revise o valor antes de registrar.")
    if min(juros_centavos, multa_centavos, desconto_centavos) < 0 or desconto_centavos > principal_centavos:
        raise ValueError("Juros e multa devem ser positivos ou zero. O desconto pode abater até o principal.")
    motivo = motivo.strip()
    if (juros_centavos or multa_centavos or desconto_centavos) and not motivo:
        raise ValueError("Informe o motivo dos juros, da multa ou do desconto.")
    pagamento = PagamentoFatura(
        uuid4().hex, cartao_id, vencimento, data_pagamento,
        principal_centavos, juros_centavos, multa_centavos, desconto_centavos, motivo, parcela_id,
    )
    _validar_baixas_direcionadas(replace(fatura, pagamentos=(*fatura.pagamentos, pagamento)))
    compras, _ = compras_e_parcelas(base, vencimento)
    existentes = {item.id for item in base.compras}
    fixadas = [item for item in fatura.parcelas if item.compra_id not in existentes]
    return replace(base, pagamentos_fatura=[*base.pagamentos_fatura, pagamento],
                   compras=[*base.compras, *(compras[item.compra_id] for item in fixadas)],
                   parcelas=[*base.parcelas, *fixadas])


def ratear_principal(fatura: Fatura, *, validar_direcionados: bool = False) -> dict[str, int]:
    pagos = {item.parcela_id: item.pago_centavos for item in fatura.vinculos}
    pagos_antes = fatura.vinculos[-1].principal_fatura_centavos if fatura.vinculos else 0
    cobertos = fatura.coberturas
    pagos = {p.id: pagos.get(p.id, 0) for p in fatura.parcelas}
    limites = {p.id: p.valor_centavos - pagos[p.id] - cobertos.get(p.id, 0) for p in fatura.parcelas}
    geral = 0
    for pagamento in fatura.pagamentos:
        anterior = min(pagos_antes, pagamento.principal_centavos)
        pagos_antes -= anterior
        principal = pagamento.principal_centavos - anterior
        if not principal:
            continue
        alvo = pagamento.parcela_id
        if not alvo:
            geral += principal
            continue
        _distribuir_principal(fatura.parcelas, limites, pagos, geral)
        geral = 0
        aplicado = min(principal, limites.get(alvo, 0))
        if validar_direcionados and aplicado != principal:
            raise ValueError("A alteração compromete um pagamento registrado para uma parcela específica.")
        if aplicado:
            pagos[alvo] += aplicado
            limites[alvo] -= aplicado
    _distribuir_principal(fatura.parcelas, limites, pagos, geral)
    return pagos


def _distribuir_principal(
    parcelas: tuple[ParcelaCartao, ...], limites: dict[str, int], pagos: dict[str, int], principal: int,
) -> None:
    total = sum(limites.values())
    principal = min(principal, total)
    if not principal:
        return
    rateio = {}
    sobras = []
    for parcela in parcelas:
        rateio[parcela.id], resto = divmod(limites[parcela.id] * principal, total)
        if resto:
            sobras.append((-resto, parcela.compra_id, parcela.numero, parcela.id))
    falta = principal - sum(rateio.values())
    for _, _, _, id_parcela in sorted(sobras)[:falta]:
        rateio[id_parcela] += 1
    for id_parcela, valor in rateio.items():
        pagos[id_parcela] += valor
        limites[id_parcela] -= valor


def _validar_baixas_direcionadas(fatura: Fatura) -> None:
    datas_direcionadas = [p.data_pagamento for p in fatura.pagamentos if p.parcela_id]
    if not datas_direcionadas:
        return
    primeira = min(datas_direcionadas)
    # Os relatórios também calculam o rateio usando apenas pagamentos efetivados até a data de corte.
    for data in {p.data_pagamento for p in fatura.pagamentos if p.data_pagamento >= primeira}:
        corte = replace(
            fatura,
            pagamentos=tuple(p for p in fatura.pagamentos if p.data_pagamento <= data),
            vinculos=tuple(v for v in fatura.vinculos if v.data <= data),
        )
        ratear_principal(corte, validar_direcionados=True)


class ExcedenteFatura(ValueError):
    pass


def _validar_correcao(base: Base, nova: Base, manter_credito: bool) -> Base:
    antigas = {(item.cartao_id, item.vencimento): item for item in faturas(base) if item.vinculos}
    propostas = faturas(nova)
    propostas_por_chave = {(item.cartao_id, item.vencimento): item for item in propostas}
    for chave, anterior in antigas.items():
        item = propostas_por_chave.get(chave)
        if item is None or {p.id: p for p in anterior.parcelas} != {p.id: p for p in item.parcelas}:
            raise ValueError("Esta fatura está vinculada a um acordo. Preserve as parcelas de origem.")
    for fatura in propostas:
        _validar_baixas_direcionadas(fatura)
    if manter_credito:
        return nova
    creditos = {(item.cartao_id, item.vencimento): item.credito_centavos for item in faturas(base)}
    for fatura in propostas:
        if fatura.credito_centavos > creditos.get((fatura.cartao_id, fatura.vencimento), 0):
            data = fatura.vencimento.strftime("%d/%m/%Y")
            reais, centavos = divmod(fatura.credito_centavos, 100)
            raise ExcedenteFatura(
                f"A alteração deixaria a fatura de {data} com R$ {reais},{centavos:02d} pagos a mais. "
                "A correção fica pendente até decidir como tratar o excedente."
            )
    return nova


def mover_parcela(base: Base, parcela_id: str, vencimento: date, *,
                  seguintes: bool = False, manter_credito: bool = False) -> Base:
    alvo = _buscar(base.parcelas, parcela_id, "Parcela")
    compra = _buscar(base.compras, alvo.compra_id, "Compra")
    cartao = cartao_na_data(base, _buscar(base.cartoes, compra.cartao_id, "Cartão"), compra.data_compra)
    dia = cartao.dia_vencimento if _mes(vencimento, 0, cartao.dia_vencimento) == vencimento else vencimento.day
    parcelas = []
    for parcela in base.parcelas:
        if parcela.id == alvo.id or (
            seguintes and parcela.compra_id == alvo.compra_id and parcela.numero > alvo.numero
        ):
            parcela = replace(parcela, vencimento=_mes(vencimento, parcela.numero - alvo.numero, dia))
        parcelas.append(parcela)
    return _validar_correcao(base, replace(base, parcelas=parcelas), manter_credito)


def editar_compra(
    base: Base,
    compra_id: str,
    *,
    descricao: str,
    data_compra: date,
    valor_centavos: int,
    quantidade_parcelas: int,
    categoria: str,
    essencial: bool | None,
    tags: str,
    recalcular: bool = False,
    manter_credito: bool = False,
) -> Base:
    compra = _buscar(base.compras, compra_id, "Compra")
    descricao = descricao.strip()
    if not descricao:
        raise ValueError("Informe a descrição da compra.")
    if valor_centavos <= 0 or not 1 <= quantidade_parcelas <= valor_centavos:
        raise ValueError("Informe um valor positivo de pelo menos R$ 0,01 por parcela.")
    cartao = cartao_na_data(base, _buscar(base.cartoes, compra.cartao_id, "Cartão"), data_compra)
    nova_compra = replace(
        compra, descricao=descricao, data_compra=data_compra, valor_centavos=valor_centavos,
        quantidade_parcelas=quantidade_parcelas, categoria=categoria.strip(),
        essencial=essencial, tags=tags.strip(),
    )
    anteriores = {item.numero: item for item in base.parcelas if item.compra_id == compra_id}
    valor, resto = divmod(valor_centavos, quantidade_parcelas)
    primeiro = primeiro_vencimento(cartao, data_compra)
    parcelas = [item for item in base.parcelas if item.compra_id != compra_id]
    ultimo = primeiro
    for numero in range(1, quantidade_parcelas + 1):
        anterior = anteriores.get(numero)
        if recalcular or not anteriores:
            vencimento = _mes(primeiro, numero - 1, cartao.dia_vencimento)
        elif anterior:
            vencimento = anterior.vencimento
        else:
            vencimento = _mes(ultimo, 1, cartao.dia_vencimento)
        ultimo = vencimento
        parcelas.append(ParcelaCartao(
            anterior.id if anterior else uuid4().hex, compra_id, numero,
            valor + (numero <= resto), vencimento,
        ))
    nova = replace(base, parcelas=parcelas, compras=[
        nova_compra if item.id == compra_id else item for item in base.compras
    ])
    return _validar_correcao(base, nova, manter_credito)


def lancamentos_cartao(base: Base, *, ate: date | None = None, horizonte: date | None = None) -> list[Lancamento]:
    from .dados import Lancamento

    compras, _ = compras_e_parcelas(base, horizonte)
    cartoes = {cartao.id: cartao.nome for cartao in base.cartoes}
    lancamentos = []
    for fatura in faturas(base, ate=ate, horizonte=horizonte):
        rateio = ratear_principal(fatura)
        coberturas = fatura.coberturas
        for parcela in fatura.parcelas:
            compra = compras[parcela.compra_id]
            descricao = compra.descricao
            if compra.quantidade_parcelas > 1:
                descricao += f" ({parcela.numero}/{compra.quantidade_parcelas})"
            coberto = coberturas.get(parcela.id, 0)
            restante = parcela.valor_centavos - rateio[parcela.id] - coberto
            status = ("Parcialmente renegociada" if restante else "Renegociada") if coberto else (
                "Pago" if not restante else "Em fatura parcialmente paga" if rateio[parcela.id] else "A pagar"
            )
            lancamentos.append(Lancamento(
                id=parcela.id, tipo="Despesa", descricao=descricao, data=fatura.vencimento,
                previsto_centavos=parcela.valor_centavos,
                realizado_centavos=rateio[parcela.id] if fatura.principal_pago_centavos else None,
                status=status, origem=cartoes[fatura.cartao_id], forma="Cartão",
                data_compra=compra.data_compra, categoria=compra.categoria,
                essencial=compra.essencial, tags=compra.tags,
                recorrencia_id=serie_assinatura(compra.id),
                cartao_id=compra.cartao_id,
                renegociado_centavos=coberto,
            ))
    return lancamentos


def baixas_cartao(base: Base) -> list[tuple[date, int, int]]:
    return [
        (pagamento.data_pagamento, pagamento.total_centavos, pagamento.juros_centavos)
        for pagamento in sorted(base.pagamentos_fatura, key=lambda item: item.data_pagamento)
    ]
