"""Consultas locais em português sobre os dados financeiros."""

import re
from dataclasses import dataclass, replace
from datetime import date, timedelta

from .cartoes import faturas
from .dados import Base
from .dashboard import Filtro, _normalizar, calcular_totais, categoria_de, composicao, consultar, juros, periodo
from .fluxo import resumo_mes


MESES = ("janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro")
SUPERMERCADO = re.compile(r"\b(?:supermercados?|mercados?|mercearias?|atacarejos?|hipermercados?)\b")
_SO_PERIODO = re.compile(
    rf"(?:e\s+)?(?:(?:no|do|em|de)\s+)?"
    rf"(?:mes (?:anterior|passado|seguinte|proximo)|(?:{'|'.join(MESES)})(?: de 20\d{{2}})?)"
)


def muda_so_periodo(pergunta: str, anterior: "Consulta | None") -> bool:
    return bool(anterior and anterior.assunto and _SO_PERIODO.fullmatch(_normalizar(pergunta).rstrip("?!.")))


@dataclass(frozen=True)
class Consulta:
    ano: int
    mes: int
    escala: str = "mensal"
    assunto: str = ""
    categoria: str = ""
    cartao: str = ""
    previsao: bool = False
    descricao: str = ""
    detalhar: bool = False


def _brl(valor: int) -> str:
    reais, centavos = divmod(abs(valor), 100)
    return ("−" if valor < 0 else "") + "R$ " + f"{reais:,}".replace(",", ".") + f",{centavos:02d}"


def _encontrar(nomes, texto):
    return next((nome for nome in sorted(nomes, key=len, reverse=True)
                 if re.search(rf"(?<!\w){re.escape(_normalizar(nome))}(?!\w)", texto)), "")


def responder(base: Base, pergunta: str, atual: Consulta, anterior: Consulta | None = None,
             *, original: str = "") -> tuple[str, Consulta]:
    from .planejamento import responder_planejamento

    so_periodo = muda_so_periodo(original or pergunta, anterior)
    if so_periodo and original:
        pergunta = original
    texto = _normalizar(pergunta)
    detalhar = bool(re.search(r"\b(descri[cç]\w*|detalh\w*|liste|quais)\b", texto)) or bool(
        so_periodo and anterior and anterior.detalhar)
    seguimento = so_periodo or bool(re.match(r"e\s|mes anterior|mes seguinte", texto)
                      or re.search(r"\b(dess[ao]s?|del[ae]s?)\b", texto))
    busca = re.search(r'\bdescricao\s*:\s*"([^"]{1,120})"', texto)
    conta = re.search(
        rf"\bconta de\s+(.+?)(?=\s+(?:(?:esse|este|neste|nesse) mes|em |de (?:{'|'.join(MESES)})\b)|[?.!]|$)",
        texto,
    )
    contexto = anterior if seguimento and anterior else atual
    categorias = {categoria_de(item) for item in base.lancamentos} | {item.categoria for item in base.compras if item.categoria}
    texto_original = _normalizar(original)
    categoria = _encontrar(categorias, texto_original) or _encontrar(categorias, texto) or contexto.categoria
    cartao = _encontrar({item.nome for item in base.cartoes}, texto) or contexto.cartao
    ano_texto = re.search(r"\b20\d{2}\b", texto)
    ano = int(ano_texto[0]) if ano_texto else contexto.ano
    mes_nome = _encontrar(MESES, texto)
    mes = MESES.index(mes_nome) + 1 if mes_nome else contexto.mes
    escala = "mensal" if mes_nome else ("anual" if ano_texto else contexto.escala)
    if re.search(r"\b(este mes|esse mes|neste mes|nesse mes|mes atual)\b", texto):
        ano, mes, escala = atual.ano, atual.mes, "mensal"
    relativo = re.search(r"mes (anterior|passado|seguinte|proximo)", texto)
    if relativo:
        base_mes = date(ano, mes, 1)
        referencia = base_mes - timedelta(days=1) if relativo[1] in {"anterior", "passado"} else base_mes + timedelta(days=32)
        ano, mes, escala = referencia.year, referencia.month, "mensal"
    planejamento = responder_planejamento(base, pergunta, date(ano, mes, 1))
    if planejamento:
        return planejamento, replace(atual, ano=ano, mes=mes)

    previsao = bool(re.search(r"\b(previst\w*|previs\w*|projet\w*|projec\w*|expect\w*|estim\w*|vou gastar)\b", texto))
    assunto = next((nome for nome, expressao in (
        ("faturas", r"\bfaturas?\b"), ("juros", r"\bjuros\b"),
        ("saldo", r"\bsaldo\b"),
        ("entradas", r"\b(receita\w*|entrada\w*|receb\w*|ganh\w*)\b"),
        ("saidas", r"\b(despesa\w*|saida\w*|gast\w*|pag\w*|cust\w*)\b"),
        ("resumo", r"\b(resumo|movimento|balanco)\b"),
    ) if re.search(expressao, texto)), contexto.assunto if seguimento and anterior else "")
    descricao = busca[1] if busca else conta[1].strip() if conta else contexto.descricao
    mercado = assunto in ("", "saidas") and bool(
        SUPERMERCADO.search(texto) or SUPERMERCADO.search(_normalizar(original))
        or (seguimento and contexto.categoria == "Supermercado")
    )
    if mercado:
        categoria = "Supermercado"
    elif assunto == "saidas" and not categoria and not descricao:
        foco = re.search(r"\b(?:gastei|gastos|despesas)\s+(?:com|em)\s+(.+?)(?=\s+(?:este|esse|neste|nesse|no mes|em \d)\b|[?!.,]|$)",
                         texto_original or texto)
        if foco:
            termo = foco[1].strip()
            if (termo and termo not in {"tudo", "geral", "total"}
                    and termo.split()[0] not in {*MESES, "todo", "toda"}
                    and not re.match(r"\d", termo)):
                descricao = termo
    if conta:
        fornecedor = re.sub(r"^(?:energia|luz)\s+", "", descricao)
        descricao = fornecedor or descricao
    if not assunto and not categoria and not descricao:
        return ("Posso consultar entradas, gastos por categoria, juros ou faturas. Experimente “Quanto gastei com supermercado em outubro?” ou “Mostre as faturas de dezembro de 2026”.", contexto)
    consulta = replace(contexto, ano=ano, mes=mes, escala=escala, assunto=assunto or "saidas",
                       categoria=categoria, cartao=cartao, previsao=previsao or (seguimento and contexto.previsao),
                       descricao=descricao, detalhar=detalhar or bool(descricao))
    inicio, fim = periodo(ano, mes, escala)
    cabecalho = f"{inicio:%d/%m/%Y} a {fim:%d/%m/%Y}"
    if assunto == "saldo":
        resumo = resumo_mes(base, ano, mes)
        saldo = resumo.projecao if consulta.previsao else resumo.saldo_disponivel
        if saldo is None:
            return f"Não há saldo calculável para {MESES[mes-1]} de {ano}. Confira o saldo inicial e sua data em Configurações.", consulta
        rotulo = "O saldo projetado para fechar" if consulta.previsao else "O saldo disponível em"
        return f"{rotulo} {MESES[mes-1]} de {ano} é de {_brl(saldo)}.", consulta
    if assunto == "juros":
        eventos = juros(base, inicio, fim)
        return f"{cabecalho}\nJuros pelas datas efetivas de baixa: {_brl(sum(x.centavos for x in eventos))} em {len(eventos)} registros.", consulta
    if assunto == "faturas":
        nomes = {c.id: c.nome for c in base.cartoes}
        recorte = [x for x in faturas(base, horizonte=fim) if inicio <= x.vencimento <= fim and (not cartao or nomes[x.cartao_id] == cartao)]
        linhas = [
            f"{nomes[x.cartao_id]} · {x.vencimento:%d/%m}: {_brl(x.total_centavos)} • em aberto {_brl(x.saldo_centavos)}"
            + (f" • crédito {_brl(x.credito_centavos)}" if x.credito_centavos else "")
            for x in recorte
        ]
        return "\n".join((cabecalho, *(linhas or ["Nenhuma fatura encontrada no período."]))), consulta

    tipo = {"entradas": "Receita", "saidas": "Despesa"}.get(consulta.assunto, "")
    registros = consultar(base, inicio, fim, Filtro(tipo=tipo, categoria="" if mercado else categoria, cartao=cartao))
    if mercado:
        registros = [item for item in registros if any(
            SUPERMERCADO.search(_normalizar(campo)) for campo in (item.categoria, item.descricao, item.tags)
        )]
        if not registros and not descricao:
            return (f"Não encontrei gastos identificados como supermercado de {cabecalho}. "
                    "Se a compra estiver com outro nome, me diga qual é o estabelecimento.", consulta)
    if descricao and not (mercado and SUPERMERCADO.fullmatch(descricao)):
        termos = re.findall(r"\w+", descricao)
        registros = [item for item in registros if termos and all(
            re.search(rf"\b{re.escape(termo)}\b", _normalizar(item.descricao)) for termo in termos)]
    totais = calcular_totais(registros)
    if not registros:
        return f"Não encontrei lançamentos para esse recorte ({cabecalho}).", consulta
    if consulta.detalhar:
        quantidade = "1 lançamento" if len(registros) == 1 else f"{len(registros)} lançamentos"
        linhas = [f"Encontrei {quantidade} no período de {cabecalho}."]
        for item in registros[:8]:
            realizado = item.realizado_centavos
            valor = item.previsto_centavos if realizado is None else realizado
            valor_formatado = _brl(valor) if valor is not None else "Sem valor"
            linhas.append(f"• {item.descricao[:180]} · {valor_formatado} · vencimento {item.data:%d/%m} · {item.status}")
        if len(registros) > 8:
            linhas.append("Mostrando os primeiros 8 lançamentos.")
        return "\n".join(linhas), consulta
    if tipo == "Despesa":
        principal = totais.saidas_previstas if consulta.previsao else totais.saidas_realizadas
        verbo = "A previsão de gastos" if consulta.previsao else "O total de gastos realizados"
        filtro = (f" em {categoria}" if categoria else "") + (f" no cartão {cartao}" if cartao else "")
        if mercado:
            verbo = "O gasto previsto" if consulta.previsao else "Você gastou"
            valor = f" é de {_brl(principal)}" if consulta.previsao else f" {_brl(principal)}"
            return f"{verbo}{valor} em supermercado, de {cabecalho}.", consulta
        linhas = [f"{verbo}{filtro} é de {_brl(principal)}.",
                  f"No período de {cabecalho}, foram {_brl(totais.saidas_realizadas)} realizadas e {_brl(totais.saidas_previstas)} previstas."]
        categorias_destaque = composicao(registros, "Despesa", not consulta.previsao)[:3]
        if categorias_destaque and not categoria:
            linhas.append("Maiores categorias: " + ", ".join(f"{nome} ({_brl(valor)})" for nome, valor in categorias_destaque) + ".")
        linhas.append(f"Base da resposta: {len(registros)} lançamentos, pela data de vencimento.")
        return "\n".join(linhas), consulta
    if tipo == "Receita":
        total = totais.entradas_previstas if consulta.previsao else totais.entradas_realizadas
        rotulo = "A previsão de entradas é de" if consulta.previsao else "Você recebeu"
        complementar = (f"Já entrou {_brl(totais.entradas_realizadas)}." if consulta.previsao
                        else f"A previsão do período era de {_brl(totais.entradas_previstas)}.")
        return f"{rotulo} {_brl(total)} de {cabecalho}. {complementar}", consulta
    linhas = [cabecalho + (f" · {categoria}" if categoria else "") + (f" · {cartao}" if cartao else "")]
    if tipo != "Despesa":
        linhas.append(f"Entradas: {_brl(totais.entradas_realizadas)} realizadas · {_brl(totais.entradas_previstas)} previstas")
    if tipo != "Receita":
        linhas.append(f"Saídas: {_brl(totais.saidas_realizadas)} realizadas · {_brl(totais.saidas_previstas)} previstas")
    linhas.append(f"{len(registros)} lançamentos · mesmo critério por vencimento do dashboard.")
    return "\n".join(linhas), consulta
