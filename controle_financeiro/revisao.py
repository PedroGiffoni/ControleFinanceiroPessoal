"""Seleção e sugestões conservadoras para a conferência do histórico."""

import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from .dados import Pendencia
from .migracao import _CATEGORIAS_LEGADAS, _CONFIRMADO, _centavos, _normalizar


@dataclass(frozen=True)
class SugestaoRevisao:
    tipo: str | None
    vencimento: date | None
    previsto: int | None
    realizado: int | None
    confirmar_realizado: bool


def filtrar_pendencias(
    pendencias: list[Pendencia], *, ano: int | None = None, mes: int | None = None,
    decisao: str | None = None, busca: str = "",
) -> list[Pendencia]:
    termos = _normalizar(busca).split()

    def corresponde(item: Pendencia) -> bool:
        if (ano is not None and item.ano != ano) or (mes is not None and item.mes != mes):
            return False
        if decisao is not None and item.decisao != decisao:
            return False
        if not termos:
            return True
        texto = _normalizar(f"{item.descricao} {item.motivos} {item.aba} {item.ano} linha {item.linha}")
        return all(termo in texto for termo in termos)

    return sorted(
        (item for item in pendencias if corresponde(item)),
        key=lambda item: (item.ano, item.mes, item.linha, item.id),
    )


def sugerir_revisao(item: Pendencia) -> SugestaoRevisao:
    vencimento = item.data if item.data and (item.data.year, item.data.month) == (item.ano, item.mes) else None
    motivos = _normalizar(item.motivos)
    campos: dict[str, list[dict]] = defaultdict(list)
    try:
        colunas = json.loads(item.dados_originais)
    except ValueError:
        colunas = {}
    if isinstance(colunas, dict):
        for celula in colunas.values():
            if isinstance(celula, dict):
                campos[_normalizar(celula.get("cabecalho"))].append(celula)

    def numero(campo: str) -> int | None:
        celulas = campos[campo]
        if len(celulas) != 1:
            return None
        celula = celulas[0]
        return _centavos(celula.get("valor_em_cache", celula.get("valor")))

    def preenchido(campo: str) -> bool:
        return any(celula.get("valor") is not None and celula["valor"] != "" for celula in campos[campo])

    recebimentos = ("entrada prevista", "entrada paga")
    pagamentos = ("saida geral prevista", "saida paga")
    tem_receita = any(preenchido(campo) for campo in recebimentos)
    tem_despesa = any(preenchido(campo) for campo in pagamentos)
    categoria_preenchida = any(numero(categoria) for categoria in (*_CATEGORIAS_LEGADAS, "essenciais"))
    if "mistura valores de receita e despesa" in motivos or (tem_receita and (tem_despesa or categoria_preenchida)):
        return SugestaoRevisao(None, vencimento, None, None, False)
    if tem_receita:
        tipo = "Receita"
        campo_previsto, campo_realizado = recebimentos
    elif tem_despesa:
        tipo = "Despesa"
        campo_previsto, campo_realizado = pagamentos
    else:
        return SugestaoRevisao(None, vencimento, None, None, False)

    previsto, realizado = numero(campo_previsto), numero(campo_realizado)
    if previsto is None and realizado is None:
        tipo = None
    if "diverge do valor registrado nas categorias" in motivos:
        previsto = realizado = None

    marcadores = campos["pg?"]
    confirmado = len(marcadores) == 1 and _normalizar(marcadores[0].get("valor")) in _CONFIRMADO
    apenas_sem_marcacao = motivos.rstrip(".") == "valor realizado sem marcacao de baixa"
    if not confirmado and not apenas_sem_marcacao:
        realizado = None
    confirmar_realizado = realizado is not None and not confirmado
    return SugestaoRevisao(tipo, vencimento, previsto, realizado, confirmar_realizado)
