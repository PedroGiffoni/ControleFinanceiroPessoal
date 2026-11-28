"""Validação local das operações propostas pelo Gemini."""

import re
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import date

from . import fluxo
from .assistente import _brl
from .categorias import CATEGORIAS
from .dashboard import _normalizar
from .dados import Lancamento
from .valores import centavos


def pede_acao(texto):
    normal = _normalizar(texto)
    if re.match(r"^(como|por que|quanto|qual|quais|quando|se eu|e se|posso)\b", normal):
        return False
    return bool(re.search(
        r"\b(anot[ea]|adicion[ea]|acrescent[ea]|cadastr[ea]|registr[ea]|"
        r"lanc[ae]|inclu[ai]|edit[ae]|alter[ae]|corrij[ae]|mud[ae]|"
        r"de baixa|dar baixa|marqu[ea] como|baix[ea]|recebi|paguei|gastei|comprei|"
        r"quero (?:lancar|registrar|adicionar|editar|alterar|corrigir)|"
        r"preciso (?:lancar|registrar|adicionar|editar|alterar|corrigir))\b",
        normal,
    ))


def _data(valor):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", valor):
        raise ValueError("Informe uma data no pedido, por exemplo 27/11/2026.")
    return date.fromisoformat(valor)


def _valor(valor):
    quantia = centavos(valor)
    if not 0 < quantia <= 10**11:
        raise ValueError("Informe um valor positivo dentro da faixa aceita.")
    return quantia


def _categoria(nome):
    tipos = {classe for classe, nomes in CATEGORIAS.items()
             if any(_normalizar(categoria) == _normalizar(nome) for categoria in nomes)}
    return next(iter(tipos)) if len(tipos) == 1 else None


@dataclass(frozen=True)
class Proposta:
    operacao: str
    antes: Lancamento | None
    depois: Lancamento
    resumo: str

    def aplicar(self, base):
        if self.antes is None:
            if any(item.id == self.depois.id for item in base.lancamentos):
                raise ValueError("Esse lançamento já foi gravado.")
            return replace(base, lancamentos=[*base.lancamentos, self.depois])
        item = next((item for item in base.lancamentos if item.id == self.antes.id), None)
        if item != self.antes:
            raise ValueError("O lançamento mudou após a revisão. Peça a operação novamente.")
        return replace(base, lancamentos=[self.depois if item.id == self.antes.id else item
                                         for item in base.lancamentos])


def preparar(base, dados, hoje, identificador):
    if not isinstance(dados, dict):
        raise ValueError("Não entendi a operação solicitada.")
    campos = ("operacao", "alvo", "data_alvo", "descricao", "valor", "data", "categoria", "tipo", "liquidado")
    if (set(dados) - set(campos)
            or any(not isinstance(dados.get(campo, ""), str) or len(dados.get(campo, "")) > 200
                   for campo in campos)):
        raise ValueError("A operação retornou campos inválidos.")
    dados = {campo: dados.get(campo, "").strip() for campo in campos}
    operacao = dados["operacao"]
    nova = deepcopy(base)
    antes = None
    if operacao in ("despesa", "receita"):
        if not dados["descricao"] or not dados["valor"]:
            raise ValueError("Informe a descrição e o valor do lançamento.")
        tipo = operacao.capitalize()
        categoria = dados["categoria"]
        essencial = _categoria(categoria) if tipo == "Despesa" else None
        if tipo == "Despesa" and essencial is None:
            essencial = False
        dia = _data(dados["data"]) if dados["data"] else hoje
        valor = _valor(dados["valor"])
        item = fluxo.adicionar_lancamento(
            nova, tipo=tipo, descricao=dados["descricao"], data=dia,
            valor_centavos=valor, categoria=categoria, essencial=essencial,
        )
        if dados["liquidado"] == "sim":
            item = fluxo.registrar_baixa(nova, item.id, dia, valor)
        item = replace(item, id=identificador, origem="Gemini")
    elif operacao in ("editar", "baixa"):
        alvo = _normalizar(dados["alvo"])
        if not alvo:
            raise ValueError("Informe a descrição do lançamento que deseja alterar.")
        data_alvo = _data(dados["data_alvo"]) if dados["data_alvo"] else None
        tipo = dados["tipo"].capitalize()
        candidatos = [
            item for item in base.lancamentos if not item.cancelado
            and (data_alvo is None or item.data == data_alvo)
            and (tipo not in ("Receita", "Despesa") or item.tipo == tipo)
            and (operacao != "baixa" or item.data_baixa is None)
        ]
        exatos = [item for item in candidatos if alvo in (_normalizar(item.descricao), item.id.casefold())]
        candidatos = exatos or [item for item in candidatos if alvo in _normalizar(item.descricao)]
        if len(candidatos) != 1:
            raise ValueError("Não encontrei um lançamento único. Informe a descrição e o vencimento original.")
        antes = candidatos[0]
        if antes.cartao_id:
            raise ValueError("Esse lançamento pertence a cartão. Ajuste a compra ou a fatura no Windows.")
        if operacao == "baixa":
            valor = _valor(dados["valor"]) if dados["valor"] else (
                antes.realizado_centavos if antes.realizado_centavos is not None else antes.previsto_centavos
            )
            if valor is None:
                raise ValueError("Informe o valor efetivo da baixa.")
            dia = _data(dados["data"]) if dados["data"] else hoje
            item = fluxo.registrar_baixa(nova, antes.id, dia, valor, "Baixa confirmada no Assistente")
        else:
            mudancas = {}
            if dados["descricao"]:
                mudancas["descricao"] = dados["descricao"]
            if dados["valor"]:
                mudancas["previsto_centavos"] = _valor(dados["valor"])
            if dados["data"]:
                mudancas["data"] = _data(dados["data"])
            if dados["categoria"]:
                mudancas["categoria"] = dados["categoria"]
                classe = _categoria(dados["categoria"])
                if antes.tipo == "Despesa" and classe is not None:
                    mudancas["essencial"] = classe
            if not mudancas:
                raise ValueError("Informe o novo valor, descrição, vencimento ou categoria.")
            item = fluxo.editar_lancamento(nova, antes.id, **mudancas)
    else:
        raise ValueError("Posso registrar despesa ou receita, editar um lançamento ou registrar uma baixa.")
    valores = []
    if item.previsto_centavos is not None:
        valores.append(f"Previsto: {_brl(item.previsto_centavos)}")
    if item.realizado_centavos is not None:
        valores.append(f"Realizado: {_brl(item.realizado_centavos)}")
    detalhes = [f"{item.tipo} · {item.descricao}", f"Vencimento: {item.data:%d/%m/%Y}", *valores]
    if item.data_baixa:
        detalhes.append(f"Baixa em {item.data_baixa:%d/%m/%Y}")
    if item.categoria:
        detalhes.append(f"Categoria: {item.categoria}")
    if operacao == "editar":
        detalhes.insert(0, f"Editar {antes.descricao} ({antes.data:%d/%m/%Y})")
    return Proposta(operacao, antes, item, "\n".join(detalhes))
