"""Agregações do relatório sobre os mesmos lançamentos do fluxo de caixa."""

from __future__ import annotations

import re
from calendar import monthrange
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from unicodedata import combining, normalize

from .dados import Base, Lancamento
from .fluxo import lancamentos_do_periodo


MESES_CURTOS = ("Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez")


@dataclass(frozen=True)
class Filtro:
    tipo: str = ""
    categoria: str = ""
    essencialidade: str = ""
    grupo: str = ""
    cartao: str = ""


@dataclass(frozen=True)
class Totais:
    entradas_previstas: int = 0
    entradas_realizadas: int = 0
    saidas_previstas: int = 0
    saidas_realizadas: int = 0

    def series(self) -> tuple[int, int, int, int]:
        return (self.entradas_previstas, self.entradas_realizadas,
                self.saidas_previstas, self.saidas_realizadas)


@dataclass(frozen=True)
class Juro:
    data: date
    descricao: str
    centavos: int


def _normalizar(texto: str) -> str:
    return "".join(letra for letra in normalize("NFKD", texto.strip().casefold()) if not combining(letra))


def categoria_de(lancamento: Lancamento) -> str:
    return lancamento.categoria.strip() or "Sem categoria"


def periodo(ano: int, mes: int, escala: str, dia: int = 1) -> tuple[date, date]:
    if escala == "anual":
        return date(ano, 1, 1), date(ano, 12, 31)
    if escala == "diaria":
        escolhido = date(ano, mes, dia)
        return escolhido, escolhido
    return date(ano, mes, 1), date(ano, mes, monthrange(ano, mes)[1])


def intervalo_anual(inicio: date, fim: date, ano: int, completo: bool) -> tuple[date, date]:
    if completo:
        return periodo(ano, 1, "anual")

    def transferir(data: date) -> date:
        return date(ano, data.month, min(data.day, monthrange(ano, data.month)[1]))

    return transferir(inicio), transferir(fim)


def consultar(base: Base, inicio: date, fim: date, filtro: Filtro) -> list[Lancamento]:
    cartoes = {item.id: item.nome for item in base.cartoes}
    return [lancamento for lancamento in lancamentos_do_periodo(base, inicio, fim)
            if _corresponde(lancamento, filtro, cartoes)]


def _corresponde(lancamento: Lancamento, filtro: Filtro, cartoes: dict[str, str]) -> bool:
    if lancamento.cancelado or (filtro.tipo and lancamento.tipo != filtro.tipo):
        return False
    if filtro.categoria and categoria_de(lancamento) != filtro.categoria:
        return False
    essencialidades = {"essencial": True, "nao_essencial": False, "sem_classificacao": None}
    if filtro.essencialidade and lancamento.essencial is not essencialidades[filtro.essencialidade]:
        return False
    cartao = forma_cartao(lancamento)
    nome_cartao = cartoes.get(lancamento.cartao_id) if lancamento.cartao_id else lancamento.origem
    if filtro.cartao and (not cartao or nome_cartao != filtro.cartao):
        return False
    if filtro.grupo == "cartao":
        return cartao
    if filtro.grupo:
        termos = {_normalizar(parte) for parte in re.split(r"[,;|\n]", lancamento.tags)}
        termos.add(_normalizar(categoria_de(lancamento)))
        if filtro.grupo == "casa":
            return bool(termos & {"casa", "conta da casa", "conta de casa", "contas da casa", "contas de casa"})
        if filtro.grupo == "assinatura":
            return bool(termos & {"assinatura", "assinaturas"})
    return True


def forma_cartao(lancamento: Lancamento) -> bool:
    return bool(lancamento.cartao_id) or _normalizar(lancamento.forma) == "cartao"


def calcular_totais(lancamentos: list[Lancamento]) -> Totais:
    previstos = defaultdict(int)
    realizados = defaultdict(int)
    for lancamento in lancamentos:
        previstos[lancamento.tipo] += lancamento.previsto_liquido_centavos or 0
        realizados[lancamento.tipo] += lancamento.realizado_centavos or 0
    return Totais(previstos["Receita"], realizados["Receita"], previstos["Despesa"], realizados["Despesa"])


def evolucao(lancamentos: list[Lancamento], inicio: date, fim: date, escala: str) -> list[tuple[str, Totais]]:
    if escala == "diaria":
        return [(inicio.strftime("%d/%m"), calcular_totais(lancamentos))]

    grupos = defaultdict(list)
    if escala == "anual":
        for lancamento in lancamentos:
            grupos[lancamento.data.month].append(lancamento)
        return [(MESES_CURTOS[mes - 1], calcular_totais(grupos[mes])) for mes in range(1, 13)]

    for lancamento in lancamentos:
        grupos[lancamento.data].append(lancamento)
    dias = (inicio + timedelta(days=deslocamento) for deslocamento in range((fim - inicio).days + 1))
    return [(str(dia.day), calcular_totais(grupos[dia])) for dia in dias]


def composicao(lancamentos: list[Lancamento], tipo: str, realizado: bool) -> list[tuple[str, int]]:
    valores = defaultdict(int)
    for lancamento in lancamentos:
        if lancamento.tipo == tipo:
            valor = lancamento.realizado_centavos if realizado else lancamento.previsto_liquido_centavos
            if valor is not None:
                valores[categoria_de(lancamento)] += valor
    return sorted(valores.items(), key=lambda par: (-abs(par[1]), par[0].casefold()))


def juros(base: Base, inicio: date, fim: date) -> list[Juro]:
    eventos = [Juro(lancamento.data_baixa, lancamento.descricao, lancamento.juros_centavos)
               for lancamento in base.lancamentos
               if not lancamento.cancelado and lancamento.data_baixa is not None
               and lancamento.realizado_centavos is not None
               and inicio <= lancamento.data_baixa <= fim and lancamento.juros_centavos]
    cartoes = {cartao.id: cartao.nome for cartao in base.cartoes}
    eventos.extend(Juro(pagamento.data_pagamento,
                        f"Fatura · {cartoes.get(pagamento.cartao_id, 'Cartão')}", pagamento.juros_centavos)
                   for pagamento in base.pagamentos_fatura
                   if inicio <= pagamento.data_pagamento <= fim and pagamento.juros_centavos)
    return sorted(eventos, key=lambda evento: (evento.data, evento.descricao.casefold()))


def juros_previstos(base: Base, inicio: date, fim: date) -> list[Juro]:
    parcelas = {item.id: item.juros_centavos for item in base.parcelas_acordo}
    return sorted(
        (Juro(item.data, item.descricao, parcelas[item.id]) for item in base.lancamentos
         if not item.cancelado and inicio <= item.data <= fim and parcelas.get(item.id)),
        key=lambda item: (item.data, item.descricao.casefold()),
    )
