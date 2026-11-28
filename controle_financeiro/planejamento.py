"""Orçamento, projeção diária e conciliação do caixa local."""

import csv
import re
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from hashlib import sha256

from .cartoes import faturas, registrar_pagamento
from .dados import Conciliacao, Lancamento
from .dashboard import _normalizar, categoria_de
from .fluxo import _lancamentos_proprios, _movimentos, lancamentos_do_periodo, registrar_baixa
from .valores import centavos


def saldo_conta(base, conta, ate):
    if ate < conta.data:
        return 0
    movimentos = sum(
        (item.realizado_centavos or 0) * (1 if item.tipo == "Receita" else -1)
        for item in base.lancamentos if item.conta_id == conta.id and not item.cancelado
        and item.data_baixa and conta.data <= item.data_baixa <= ate
    )
    transferencias = sum(
        item.valor_centavos * ((item.destino == conta.id) - (item.origem == conta.id))
        for item in base.transferencias if conta.data <= item.data <= ate
    )
    pagamentos = sum(
        item.total_centavos for item in base.pagamentos_fatura
        if conta.data <= item.data_pagamento <= ate
        and any(vinculo.referencia == item.id and vinculo.conta_id == conta.id
                for vinculo in base.conciliacoes)
    )
    return conta.abertura_centavos + movimentos + transferencias - pagamentos


def uso_categoria(base, mes, categoria):
    fim = (mes.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    realizado = comprometido = 0
    for item in lancamentos_do_periodo(base, mes, fim):
        if item.tipo != "Despesa" or item.cancelado or categoria_de(item) != categoria:
            continue
        pago = item.realizado_centavos or 0
        realizado += pago
        if item.realizado_centavos is None or item.cartao_id:
            comprometido += max(0, (item.previsto_liquido_centavos or 0) - pago)
    return realizado, comprometido


def projetar(base, inicio, fim, hoje=None):
    hoje = hoje or date.today()
    if fim < inicio:
        raise ValueError("Selecione um período válido.")
    if base.abertura is None:
        return []
    inicio = max(inicio, base.abertura.data)
    corte = min(hoje, fim)
    variacoes = {}

    def incluir(dia, valor):
        variacoes[dia] = variacoes.get(dia, 0) + valor

    for dia, entrada, saida, _ in _movimentos(base):
        if base.abertura.data <= dia <= fim:
            incluir(dia, entrada - saida)
    for item in base.investimentos:
        if base.abertura.data <= item.data <= fim:
            incluir(item.data, item.valor_centavos if item.tipo == "Resgate" else -item.valor_centavos)
    if hoje <= fim:
        for item in _lancamentos_proprios(base, date.min, fim):
            if not item.cancelado and item.realizado_centavos is None:
                valor = item.previsto_liquido_centavos or 0
                incluir(max(hoje, item.data), valor if item.tipo == "Receita" else -valor)
        for fatura in faturas(base, ate=fim, horizonte=fim):
            if fatura.vencimento <= fim:
                incluir(max(corte, fatura.vencimento), -max(0, fatura.saldo_centavos))
    saldo = base.abertura.saldo_centavos + sum(valor for dia, valor in variacoes.items() if dia < inicio)
    linhas = []
    while inicio <= fim:
        movimento = variacoes.get(inicio, 0)
        saldo += movimento
        linhas.append((inicio, movimento, saldo))
        if inicio == fim:
            break
        inicio += timedelta(days=1)
    return linhas


def responder_planejamento(base, pergunta, mes, hoje=None):
    from .assistente import _brl

    texto = _normalizar(pergunta)
    if re.search(r"\b(orcamento|limite|cabe)\b", texto):
        limites = [item for item in base.limites if item.mes == mes]
        if not limites:
            return f"Defina os limites de {mes:%m/%Y} em Planejamento → Orçamento."
        mencionados = [item for item in limites if _normalizar(item.categoria) in texto]
        if not mencionados:
            palavras = {palavra.rstrip("s") for palavra in re.findall(r"\b\w{4,}\b", texto)
                        if palavra not in {"cabe", "limite", "orcamento", "gasto", "gastar"}}
            mencionados = [item for item in limites if palavras.intersection(
                palavra.rstrip("s") for palavra in re.findall(r"\b\w{4,}\b", _normalizar(item.categoria))
            )]
        valor = re.search(r"r\$\s*(\d[\d.,]*)", texto)
        if valor and len(mencionados) != 1:
            return "Informe o nome da categoria e o valor em reais para simular essa compra."
        linhas = []
        for item in mencionados or limites:
            pago, comprometido = uso_categoria(base, mes, item.categoria)
            livre = item.valor_centavos - pago - comprometido
            linha = f"{item.categoria}: {_brl(livre)} disponíveis em {mes:%m/%Y}."
            if valor:
                try:
                    restante = livre - centavos(valor[1])
                except ValueError:
                    return "Informe um valor válido, como R$ 180,00."
                linha += (f" Após a compra, sobram {_brl(restante)}." if restante >= 0
                          else f" A compra excede o limite em {_brl(-restante)}.")
            linhas.append(linha)
        return "\n".join(linhas)
    if not re.search(r"\b(caixa projetado|projecao diaria|saldo negativo|vai faltar)\b", texto):
        return ""
    fim = (mes.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    dias = projetar(base, mes, fim, hoje)
    if not dias:
        return "Defina o saldo inicial em Configurações para calcular a projeção."
    negativo = next((dia for dia, _, saldo in dias if saldo < 0), None)
    aviso = f" Primeiro dia negativo: {negativo:%d/%m/%Y}." if negativo else " Nenhum dia negativo no período."
    return f"Caixa no fim de {mes:%m/%Y}: {_brl(dias[-1][2])}.{aviso}"


@dataclass(frozen=True)
class LinhaExtrato:
    id: str
    data: date
    descricao: str
    valor: int


def ler_extrato(caminho, conta_id):
    texto = caminho.read_bytes()
    try:
        texto = texto.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = texto.decode("cp1252")
    linhas = []
    if caminho.suffix.lower() == ".ofx":
        for bloco in re.findall(r"<STMTTRN\s*>(.*?)</STMTTRN\s*>", texto, re.I | re.S):
            campos = dict((tag.upper(), valor.strip()) for tag, valor in re.findall(r"<(\w+)>([^<\r\n]+)", bloco))
            bruto = campos["DTPOSTED"][:8]
            linhas.append((date(int(bruto[:4]), int(bruto[4:6]), int(bruto[6:])),
                          campos.get("MEMO") or campos.get("NAME") or "Movimento bancário",
                          campos["TRNAMT"], campos.get("FITID", "")))
    else:
        dialecto = csv.Sniffer().sniff(texto[:4096], delimiters=";,")
        for linha in csv.DictReader(texto.splitlines(), dialect=dialecto):
            campos = {_normalizar(chave.strip()): (valor or "").strip()
                      for chave, valor in linha.items() if chave}
            bruto = campos["data"]
            if "/" in bruto:
                dia, mes, ano = map(int, bruto.split("/"))
                dia = date(ano, mes, dia)
            else:
                dia = date.fromisoformat(bruto)
            linhas.append((dia, campos["descricao"], campos["valor"], campos.get("id", "")))
    if not linhas:
        raise ValueError("O extrato está vazio ou o formato não é reconhecido.")
    ocorrencias = {}
    resultado = []
    for dia, descricao, bruto, externo in linhas:
        try:
            numero = Decimal(bruto.replace(".", "").replace(",", ".") if "," in bruto else bruto)
            if not numero.is_finite() or abs(numero) > 10**10 or numero * 100 != int(numero * 100):
                raise ValueError("O valor do extrato deve ter até duas casas decimais.")
            valor = int(numero * 100)
        except InvalidOperation as erro:
            raise ValueError("Valor inválido no extrato.") from erro
        if valor == 0:
            continue
        chave = externo or f"{dia}|{descricao}|{valor}"
        ocorrencias[chave] = ocorrencias.get(chave, 0) + 1
        if externo and ocorrencias[chave] > 1:
            raise ValueError("O extrato contém identificadores repetidos.")
        id_item = sha256(f"{conta_id}|{chave}|{ocorrencias[chave]}".encode()).hexdigest()
        resultado.append(LinhaExtrato(id_item, dia, descricao, valor))
    return resultado


def conciliar(base, conta, decisoes):
    nova = replace(base, lancamentos=list(base.lancamentos), conciliacoes=list(base.conciliacoes))
    usados = {item.id for item in nova.conciliacoes}
    referencias = {item.referencia for item in nova.conciliacoes}
    for linha, acao in decisoes:
        if not acao or linha.id in usados:
            continue
        if linha.data < conta.data:
            raise ValueError("O movimento antecede a abertura da conta.")
        valor = abs(linha.valor)
        tipo = "Receita" if linha.valor > 0 else "Despesa"
        if acao == "novo":
            registro = Lancamento(linha.id, tipo, linha.descricao, linha.data, valor, valor,
                                  "Recebido" if tipo == "Receita" else "Pago",
                                  origem="Extrato", data_baixa=linha.data, conta_id=conta.id)
            nova.lancamentos.append(registro)
            referencia = registro.id
        elif isinstance(acao, tuple) and acao[0] == "pagamento":
            pagamento = next((item for item in nova.pagamentos_fatura if item.id == acao[1]), None)
            if (pagamento is None or pagamento.id in referencias or
                    pagamento.data_pagamento != linha.data or pagamento.total_centavos != -linha.valor):
                raise ValueError("O pagamento existente não corresponde à linha do extrato.")
            referencia = pagamento.id
        elif isinstance(acao, tuple):
            cartao, vencimento = acao
            if linha.valor >= 0:
                raise ValueError("Selecione uma saída para pagar a fatura.")
            nova = registrar_pagamento(nova, cartao_id=cartao, vencimento=vencimento,
                                       data_pagamento=linha.data, principal_centavos=valor)
            referencia = nova.pagamentos_fatura[-1].id
        else:
            registro = next((item for item in nova.lancamentos if item.id == acao), None)
            if (registro is None or registro.cancelado or registro.tipo != tipo or acao in referencias
                    or registro.conta_id not in ("", conta.id)):
                raise ValueError("O lançamento selecionado não pode ser conciliado.")
            if registro.realizado_centavos is None:
                if registro.previsto_centavos != valor:
                    raise ValueError("O valor previsto mudou. Reabra a conciliação.")
                registrar_baixa(nova, acao, linha.data, valor, "Conciliado com extrato")
            elif registro.realizado_centavos != valor or registro.data_baixa not in (None, linha.data):
                raise ValueError("O valor ou a data da baixa existente difere do extrato.")
            nova.lancamentos = [replace(item, conta_id=conta.id, data_baixa=linha.data)
                                if item.id == acao else item for item in nova.lancamentos]
            referencia = acao
        nova.conciliacoes.append(Conciliacao(linha.id, referencia, conta.id))
        usados.add(linha.id)
        referencias.add(referencia)
    return nova
