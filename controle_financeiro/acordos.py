"""Renegociação de parcelas de cartão sem duplicar compromissos."""

from dataclasses import dataclass, replace
from datetime import date
from uuid import uuid4

from .cartoes import _mes, compras_e_parcelas, faturas, ratear_principal
from .dados import Base, Lancamento


@dataclass(frozen=True)
class VinculoAcordo:
    id: str
    acordo_id: str
    parcela_id: str
    data: date
    coberto_centavos: int
    pago_centavos: int
    principal_fatura_centavos: int


@dataclass(frozen=True)
class ParcelaAcordo:
    id: str
    acordo_id: str
    principal_centavos: int
    juros_centavos: int
    encargos_centavos: int
    desconto_centavos: int

    @property
    def total_centavos(self):
        return self.principal_centavos + self.juros_centavos + self.encargos_centavos - self.desconto_centavos


def opcoes_acordo(base: Base, data: date):
    for fatura in faturas(base, ate=data, horizonte=max(data, date.today())):
        if not fatura.saldo_centavos:
            continue
        pagos = ratear_principal(fatura)
        cobertos = fatura.coberturas
        abertos = {p.id: p.valor_centavos - pagos[p.id] - cobertos.get(p.id, 0) for p in fatura.parcelas}
        yield fatura, {id_parcela: saldo for id_parcela, saldo in abertos.items() if saldo > 0}


def origens_historicas(base: Base, data: date):
    """Despesas diretas elegíveis, sem gerar uma segunda compra de cartão."""
    for item in base.lancamentos:
        if (item.tipo != "Despesa" or item.cancelado or item.data > data
                or item.origem.startswith("acordo:")
                or not (item.aba or item.cartao_id or item.forma.casefold() in {"cartão", "cartão de crédito"})
                or (item.data_baixa and item.data_baixa > data)):
            continue
        saldo = (item.previsto_liquido_centavos or 0) - (item.realizado_centavos or 0)
        if saldo > 0:
            yield item, saldo


def parcelas_acordo(principal, juros, encargos, desconto, quantidade, primeiro, acordo_id=""):
    if min(principal, juros, encargos, desconto) < 0 or not principal or desconto > principal:
        raise ValueError("Informe um principal positivo e um desconto de até o valor do principal.")
    total = principal + juros + encargos - desconto
    if not 1 <= quantidade <= min(999, total):
        raise ValueError("Informe uma quantidade de parcelas compatível com o valor do acordo.")
    valor_base, sobra = divmod(total, quantidade)
    abatimento_base, sobra_abatimento = divmod(desconto, quantidade)
    restantes = [principal - desconto, juros, encargos]
    resultado = []
    for i in range(quantidade):
        valor = valor_base + (i < sobra)
        saldo = sum(restantes)
        divisoes = [divmod(valor * componente, saldo) for componente in restantes]
        partes = [quociente for quociente, _ in divisoes]
        falta = valor - sum(partes)
        for indice in sorted(range(3), key=lambda j: -divisoes[j][1])[:falta]:
            partes[indice] += 1
        restantes = [resto - parte for resto, parte in zip(restantes, partes, strict=True)]
        abatimento = abatimento_base + (i < sobra_abatimento)
        item = ParcelaAcordo(uuid4().hex, acordo_id, partes[0] + abatimento, partes[1], partes[2], abatimento)
        resultado.append((_mes(primeiro, i, primeiro.day), item))
    return resultado


def criar_acordo(base: Base, *, nome: str, data: date, selecao: dict[str, int], juros: int,
                 encargos: int, desconto: int, quantidade: int, primeiro: date) -> Base:
    nome = nome.strip()
    if not nome or not selecao or primeiro < data:
        raise ValueError("Informe o nome, selecione as dívidas e escolha um vencimento a partir da data do acordo.")
    if data > date.today():
        raise ValueError("Use a data em que o acordo já foi firmado.")
    id_acordo = uuid4().hex
    vinculos = []
    fixadas = []
    existentes = {item.id for item in base.parcelas}
    compras, _ = compras_e_parcelas(base, max(data, date.today()))
    restantes = dict(selecao)
    historicos = {}
    for item, saldo in origens_historicas(base, data):
        chave = f"historico:{item.id}"
        if chave not in restantes:
            continue
        valor = restantes.pop(chave)
        if not 0 < valor <= saldo:
            raise ValueError("Um valor histórico ultrapassa o saldo em aberto.")
        if any(v.parcela_id == chave and v.data > data for v in base.vinculos_acordo):
            raise ValueError("Use uma data a partir dos acordos já registrados para a despesa.")
        historicos[item.id] = replace(item, renegociado_centavos=item.renegociado_centavos + valor)
        vinculos.append(VinculoAcordo(uuid4().hex, id_acordo, chave, data, valor,
                                     item.realizado_centavos or 0, item.realizado_centavos or 0))
    for fatura, abertos in opcoes_acordo(base, data):
        ids = restantes.keys() & abertos.keys()
        if not ids:
            continue
        if any(pagamento.data_pagamento > data for pagamento in base.pagamentos_fatura
               if pagamento.cartao_id == fatura.cartao_id and pagamento.vencimento == fatura.vencimento):
            raise ValueError("Há pagamento posterior à data do acordo na fatura selecionada.")
        if any(item.data > data and item.parcela_id in abertos for item in base.vinculos_acordo):
            raise ValueError("Use uma data a partir dos acordos já registrados nessa fatura.")
        pagos = ratear_principal(fatura)
        escolhidos = {id_parcela: restantes.pop(id_parcela) for id_parcela in ids}
        if any(not 0 < valor <= abertos[id_parcela] for id_parcela, valor in escolhidos.items()):
            raise ValueError("Um valor selecionado ultrapassa o saldo em aberto.")
        for parcela in fatura.parcelas:
            vinculos.append(VinculoAcordo(
                uuid4().hex, id_acordo, parcela.id, data, escolhidos.get(parcela.id, 0),
                pagos[parcela.id], fatura.principal_pago_centavos,
            ))
            if parcela.id not in existentes:
                fixadas.append(parcela)
                existentes.add(parcela.id)
    if restantes:
        raise ValueError("Uma das parcelas selecionadas já não tem saldo em aberto na data do acordo.")
    principal = sum(item.coberto_centavos for item in vinculos)
    parcelas = parcelas_acordo(principal, juros, encargos, desconto, quantidade, primeiro, id_acordo)
    lancamentos = [
        Lancamento(item.id, "Despesa", f"{nome} ({i}/{quantidade})", vencimento,
                   item.total_centavos, None, "Previsto", origem=f"acordo:{id_acordo}",
                   categoria="Dívidas e encargos", essencial=True)
        for i, (vencimento, item) in enumerate(parcelas, 1)
    ]
    compras_existentes = {item.id for item in base.compras}
    novas_compras = {item.compra_id: compras[item.compra_id] for item in fixadas if item.compra_id not in compras_existentes}
    return replace(base, lancamentos=[*(historicos.get(item.id, item) for item in base.lancamentos), *lancamentos],
                   compras=[*base.compras, *novas_compras.values()], parcelas=[*base.parcelas, *fixadas],
                   vinculos_acordo=[*base.vinculos_acordo, *vinculos],
                   parcelas_acordo=[*base.parcelas_acordo, *(item for _, item in parcelas)])
