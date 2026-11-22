"""Ciclos de cartão, parcelas e baixas de faturas em centavos."""

from __future__ import annotations

from calendar import monthrange
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date
from typing import TYPE_CHECKING
from uuid import uuid4

if TYPE_CHECKING:
    from .dados import Base, Lancamento


@dataclass(frozen=True)
class Cartao:
    id: str
    nome: str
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

    @property
    def total_centavos(self) -> int:
        return self.principal_centavos + self.juros_centavos + self.multa_centavos - self.desconto_centavos


@dataclass(frozen=True)
class Fatura:
    cartao_id: str
    vencimento: date
    parcelas: tuple[ParcelaCartao, ...]
    pagamentos: tuple[PagamentoFatura, ...]

    @property
    def total_centavos(self) -> int:
        return sum(parcela.valor_centavos for parcela in self.parcelas)

    @property
    def principal_pago_centavos(self) -> int:
        return sum(pagamento.principal_centavos for pagamento in self.pagamentos)

    @property
    def saldo_centavos(self) -> int:
        return self.total_centavos - self.principal_pago_centavos

    @property
    def status(self) -> str:
        if self.saldo_centavos == 0:
            return "Pago"
        if self.principal_pago_centavos:
            return "Em fatura parcialmente paga"
        return "A pagar"


def _mes(data: date, meses: int, dia: int) -> date:
    indice = data.year * 12 + data.month - 1 + meses
    ano, mes = divmod(indice, 12)
    mes += 1
    return date(ano, mes, min(dia, monthrange(ano, mes)[1]))


def primeiro_vencimento(cartao: Cartao, dia_compra: date) -> date:
    fechamento = _mes(dia_compra, 0, cartao.dia_fechamento)
    meses = int(dia_compra > fechamento) + int(cartao.dia_vencimento <= cartao.dia_fechamento)
    return _mes(dia_compra, meses, cartao.dia_vencimento)


def salvar_cartao(base: Base, nome: str, dia_fechamento: int, dia_vencimento: int, *, id: str = "") -> Base:
    nome = nome.strip()
    if not nome:
        raise ValueError("Informe o nome do cartão.")
    if not (1 <= dia_fechamento <= 31 and 1 <= dia_vencimento <= 31):
        raise ValueError("Use dias de fechamento e vencimento entre 1 e 31.")
    if any(cartao.nome.casefold() == nome.casefold() and cartao.id != id for cartao in base.cartoes):
        raise ValueError("Já existe um cartão com esse nome.")
    cartao = Cartao(id or uuid4().hex, nome, dia_fechamento, dia_vencimento)
    if id:
        _buscar(base.cartoes, id, "Cartão")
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
) -> Base:
    cartao = _buscar(base.cartoes, cartao_id, "Cartão")
    descricao = descricao.strip()
    if not descricao:
        raise ValueError("Informe a descrição da compra.")
    if valor_centavos <= 0 or not 1 <= quantidade_parcelas <= valor_centavos:
        raise ValueError("Informe um valor positivo de pelo menos R$ 0,01 por parcela.")
    compra = CompraCartao(
        uuid4().hex, cartao_id, descricao, data_compra, valor_centavos,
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


def faturas(base: Base, *, ate: date | None = None) -> list[Fatura]:
    cartoes_das_compras = {compra.id: compra.cartao_id for compra in base.compras}
    parcelas = defaultdict(list)
    pagamentos = defaultdict(list)
    for parcela in base.parcelas:
        parcelas[cartoes_das_compras[parcela.compra_id], parcela.vencimento].append(parcela)
    for pagamento in base.pagamentos_fatura:
        if ate is None or pagamento.data_pagamento <= ate:
            pagamentos[pagamento.cartao_id, pagamento.vencimento].append(pagamento)
    return [
        Fatura(cartao_id, vencimento, tuple(parcelas[cartao_id, vencimento]), tuple(pagamentos[cartao_id, vencimento]))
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
) -> Base:
    fatura = next(
        (fatura for fatura in faturas(base) if fatura.cartao_id == cartao_id and fatura.vencimento == vencimento),
        None,
    )
    if fatura is None:
        raise ValueError("Selecione uma fatura com parcelas.")
    if principal_centavos <= 0:
        raise ValueError("Informe o valor do principal baixado.")
    if principal_centavos > fatura.saldo_centavos:
        raise ValueError("O principal supera o saldo da fatura. Revise o valor antes de registrar.")
    if min(juros_centavos, multa_centavos, desconto_centavos) < 0 or desconto_centavos > principal_centavos:
        raise ValueError("Juros e multa devem ser positivos ou zero. O desconto pode abater até o principal.")
    motivo = motivo.strip()
    if (juros_centavos or multa_centavos or desconto_centavos) and not motivo:
        raise ValueError("Informe o motivo dos juros, da multa ou do desconto.")
    pagamento = PagamentoFatura(
        uuid4().hex, cartao_id, vencimento, data_pagamento,
        principal_centavos, juros_centavos, multa_centavos, desconto_centavos, motivo,
    )
    return replace(base, pagamentos_fatura=[*base.pagamentos_fatura, pagamento])


def ratear_principal(fatura: Fatura) -> dict[str, int]:
    total = fatura.total_centavos
    principal = fatura.principal_pago_centavos
    if not total:
        return {}
    rateio = {}
    sobras = []
    for parcela in fatura.parcelas:
        rateio[parcela.id], resto = divmod(parcela.valor_centavos * principal, total)
        sobras.append((-resto, parcela.compra_id, parcela.numero, parcela.id))
    falta = principal - sum(rateio.values())
    for _, _, _, id_parcela in sorted(sobras)[:falta]:
        rateio[id_parcela] += 1
    return rateio


def _validar_correcao(nova: Base) -> Base:
    for fatura in faturas(nova):
        if fatura.saldo_centavos < 0:
            data = fatura.vencimento.strftime("%d/%m/%Y")
            reais, centavos = divmod(-fatura.saldo_centavos, 100)
            raise ValueError(
                f"A alteração deixaria a fatura de {data} com R$ {reais},{centavos:02d} pagos a mais. "
                "A correção fica pendente até decidir como tratar o excedente."
            )
    return nova


def mover_parcela(base: Base, parcela_id: str, vencimento: date, *, seguintes: bool = False) -> Base:
    alvo = _buscar(base.parcelas, parcela_id, "Parcela")
    compra = _buscar(base.compras, alvo.compra_id, "Compra")
    cartao = _buscar(base.cartoes, compra.cartao_id, "Cartão")
    dia = cartao.dia_vencimento if _mes(vencimento, 0, cartao.dia_vencimento) == vencimento else vencimento.day
    parcelas = []
    for parcela in base.parcelas:
        if parcela.id == alvo.id or (
            seguintes and parcela.compra_id == alvo.compra_id and parcela.numero > alvo.numero
        ):
            parcela = replace(parcela, vencimento=_mes(vencimento, parcela.numero - alvo.numero, dia))
        parcelas.append(parcela)
    return _validar_correcao(replace(base, parcelas=parcelas))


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
) -> Base:
    compra = _buscar(base.compras, compra_id, "Compra")
    descricao = descricao.strip()
    if not descricao:
        raise ValueError("Informe a descrição da compra.")
    if valor_centavos <= 0 or not 1 <= quantidade_parcelas <= valor_centavos:
        raise ValueError("Informe um valor positivo de pelo menos R$ 0,01 por parcela.")
    cartao = _buscar(base.cartoes, compra.cartao_id, "Cartão")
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
    return _validar_correcao(nova)


def lancamentos_cartao(base: Base, *, ate: date | None = None) -> list[Lancamento]:
    from .dados import Lancamento

    compras = {compra.id: compra for compra in base.compras}
    cartoes = {cartao.id: cartao.nome for cartao in base.cartoes}
    lancamentos = []
    for fatura in faturas(base, ate=ate):
        rateio = ratear_principal(fatura)
        for parcela in fatura.parcelas:
            compra = compras[parcela.compra_id]
            descricao = compra.descricao
            if compra.quantidade_parcelas > 1:
                descricao += f" ({parcela.numero}/{compra.quantidade_parcelas})"
            lancamentos.append(Lancamento(
                id=parcela.id, tipo="Despesa", descricao=descricao, data=fatura.vencimento,
                previsto_centavos=parcela.valor_centavos,
                realizado_centavos=rateio[parcela.id] if fatura.principal_pago_centavos else None,
                status=fatura.status, origem=cartoes[fatura.cartao_id], forma="Cartão",
                data_compra=compra.data_compra, categoria=compra.categoria,
                essencial=compra.essencial, tags=compra.tags,
            ))
    return lancamentos


def baixas_cartao(base: Base) -> list[tuple[date, int, int]]:
    return [
        (pagamento.data_pagamento, pagamento.total_centavos, pagamento.juros_centavos)
        for pagamento in sorted(base.pagamentos_fatura, key=lambda item: item.data_pagamento)
    ]
