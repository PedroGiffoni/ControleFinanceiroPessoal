"""Leitura e triagem do histórico de controle financeiro de 2025 e 2026."""

import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.cell.read_only import EMPTY_CELL
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.formula import ArrayFormula, DataTableFormula

from .dados import Base, Lancamento, Pendencia


_MESES = (
    "janeiro", "fevereiro", "marco", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)
_ANOS = {2025, 2026}
_CAMPOS = {
    "pgto", "entrada prevista", "entrada paga", "saida geral prevista", "saida paga", "pg?",
}
_ABERTURAS = {"credito mes anterior", "credito do mes anterior", "saldo anterior", "saldo inicial"}
_RESUMOS = {"saldo mensal", "total do mes", "total mensal"}
_CONFIRMADO = {"ok", "pago", "recebido", "sim"}
_CATEGORIAS_LEGADAS = {
    "assinaturas": "Assinaturas",
    "compras": "Compras",
    "consertos e urgencias": "Consertos e urgências",
    "dividas": "Dívidas",
    "educacao": "Educação",
    "emprestimos": "Empréstimos",
    "inv equip": "Investimento",
    "lanches/passeios": "Lanches/Passeios",
    "supermercado": "Supermercado",
    "contas da casa": "Contas da casa",
}


def _normalizar(valor: object) -> str:
    if not isinstance(valor, str):
        return ""
    texto = unicodedata.normalize("NFD", valor.casefold())
    sem_acentos = "".join(letra for letra in texto if not unicodedata.combining(letra))
    return " ".join(sem_acentos.split())


def classificar_legado(registro: Lancamento) -> Lancamento:
    if registro.tipo != "Despesa" or not registro.aba or not registro.dados_originais:
        return registro
    try:
        colunas = json.loads(registro.dados_originais)
    except ValueError:
        return registro
    if not isinstance(colunas, dict):
        return registro

    preenchidas = {
        _normalizar(celula.get("cabecalho")) for celula in colunas.values()
        if isinstance(celula, dict) and _centavos(celula.get("valor_em_cache", celula.get("valor")))
    }
    categorias = sorted({_CATEGORIAS_LEGADAS[chave] for chave in preenchidas & _CATEGORIAS_LEGADAS.keys()})
    return replace(
        registro,
        categoria=registro.categoria or (categorias[0] if len(categorias) == 1 else ""),
        essencial=True if registro.essencial is None and "essenciais" in preenchidas else registro.essencial,
        tags=registro.tags or ", ".join(categorias if len(categorias) > 1 else []),
    )


def _periodos(nomes: list[str]) -> list[tuple[int, int, str]]:
    por_mes = defaultdict(list)
    for nome in nomes:
        partes = re.fullmatch(r"([a-z]+)(?:\s+(\d{2}|\d{4}))?", _normalizar(nome))
        if not partes or partes[1] not in _MESES:
            continue
        mes = _MESES.index(partes[1]) + 1
        ano = int(partes[2]) if partes[2] else None
        if ano is not None and ano < 100:
            ano += 2000
        if ano is None or ano in _ANOS:
            por_mes[mes].append((ano, nome))

    periodos = []
    for mes, nome_mes in enumerate(_MESES, 1):
        abas = por_mes[mes]
        explicitos = {ano for ano, _ in abas if ano is not None}
        if len(abas) != len(_ANOS) or not explicitos:
            raise ValueError(f"As abas de {nome_mes} de 2025 e 2026 estão ausentes ou ambíguas.")
        disponiveis = _ANOS - explicitos
        vistos = set()
        for ano, nome in abas:
            if ano is None:
                ano = next(iter(disponiveis))
            if ano in vistos:
                raise ValueError(f"As abas de {nome_mes} de {ano} estão duplicadas.")
            vistos.add(ano)
            periodos.append((ano, mes, nome))
    return sorted(periodos)


@dataclass(frozen=True)
class _Colunas:
    cabecalhos: tuple[object, ...]
    descricao: int
    data: int
    status: int
    receita: tuple[int, int]
    despesa: tuple[int, int]
    categorias: tuple[int, ...]

    @classmethod
    def ler(cls, valores: tuple[object, ...]) -> "_Colunas | None":
        colunas = {_normalizar(valor): indice for indice, valor in enumerate(valores) if valor}
        if not _CAMPOS <= colunas.keys():
            return None
        entrada = colunas["entrada prevista"]
        saida = colunas["saida geral prevista"]
        baixa = colunas["saida paga"]
        descricao = colunas.get("descricao", entrada - 1)
        if not 0 <= descricao < len(valores) or descricao == colunas["pgto"]:
            raise ValueError("A coluna de descrição do histórico não foi identificada.")
        categorias = tuple(indice for indice in range(saida + 1, baixa) if valores[indice])
        return cls(
            valores, descricao, colunas["pgto"], colunas["pg?"],
            (entrada, colunas["entrada paga"]), (saida, baixa), categorias,
        )


@dataclass
class _Registro:
    id: str
    aba: str
    linha: int
    ano: int
    mes: int
    data: date | None
    descricao: str
    tipo: str | None
    previsto: int | None
    realizado: int | None
    origem: str
    dados_originais: str
    motivos: list[str]

    def lancamento(self) -> Lancamento:
        assert self.data is not None and self.tipo is not None
        return Lancamento(
            self.id, self.tipo, self.descricao, self.data, self.previsto, self.realizado,
            "Realizado" if self.realizado is not None else "Previsto",
            self.aba, self.linha, self.origem, self.dados_originais,
        )

    def pendencia(self) -> Pendencia:
        return Pendencia(
            self.id, self.aba, self.linha, self.ano, self.mes, self.data, self.descricao,
            " ".join(self.motivos), self.origem, self.dados_originais,
        )


def _centavos(valor: object) -> int | None:
    if type(valor) not in (int, float):
        return None
    numero = Decimal(str(valor))
    if not numero.is_finite():
        return None
    return int((numero * 100).to_integral_value(rounding=ROUND_HALF_UP))


def _data(valor: object) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        for formato in ("%d/%m/%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(valor.strip(), formato).date()
            except ValueError:
                continue
    return None


def _originais(linha: tuple, valores: tuple, colunas: _Colunas) -> str:
    dados = {}
    for indice, celula in enumerate(linha):
        valor = celula.value
        if valor is None:
            continue
        cabecalho = colunas.cabecalhos[indice] if indice < len(colunas.cabecalhos) else None
        if indice == colunas.descricao and cabecalho is None:
            cabecalho = "Descrição"
        if isinstance(valor, ArrayFormula):
            valor = {"formula": valor.text, "intervalo": valor.ref}
        elif isinstance(valor, DataTableFormula):
            valor = dict(valor)
        campo = {"cabecalho": cabecalho, "valor": valor}
        if celula.data_type == "f" and indice in (*colunas.receita, *colunas.despesa, *colunas.categorias):
            campo["valor_em_cache"] = valores[indice]
        dados[get_column_letter(indice + 1)] = campo
    return json.dumps(dados, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _avaliar(
    valores: tuple, originais: tuple, colunas: _Colunas, periodo: tuple[int, int, str],
    numero: int, origem: str,
) -> _Registro:
    ano, mes, aba = periodo
    data = _data(valores[colunas.data])
    descricao = valores[colunas.descricao]
    descricao = descricao.strip() if isinstance(descricao, str) else ""
    motivos = []
    if not descricao:
        motivos.append("Descrição ausente ou inválida.")
    if data is None:
        motivos.append("Data ausente ou inválida.")
    elif (data.year, data.month) != (ano, mes):
        motivos.append("Data fora do mês da aba.")

    monetarios = (*colunas.receita, *colunas.despesa, *colunas.categorias)
    montantes = {indice: _centavos(valores[indice]) for indice in monetarios}
    invalidos = [
        get_column_letter(indice + 1) for indice in monetarios
        if originais[indice].value is not None and montantes[indice] is None
    ]
    if invalidos:
        motivos.append(f"Valor inválido ou fórmula sem resultado numérico em {', '.join(invalidos)}.")
    receita = tuple(montantes[indice] for indice in colunas.receita)
    despesa = tuple(montantes[indice] for indice in colunas.despesa)
    categorias = [montantes[indice] for indice in colunas.categorias if montantes[indice] is not None]
    tem_receita = any(valor is not None for valor in receita)
    tem_despesa = any(valor is not None for valor in despesa)
    tipo = None
    previsto = realizado = None
    if tem_receita and (tem_despesa or any(categorias)):
        motivos.append("A linha mistura valores de receita e despesa.")
    elif tem_receita:
        tipo = "Receita"
        previsto, realizado = receita
    elif tem_despesa:
        tipo = "Despesa"
        previsto, realizado = despesa
    else:
        motivos.append("Valor de entrada ou saída ausente.")

    referencia = {abs(valor) for valor in (previsto, realizado) if valor is not None}
    if tipo == "Despesa" and referencia and any(categorias):
        absoluto = {abs(valor) for valor in categorias}
        if max(absoluto) > max(referencia) or (
            abs(sum(categorias)) not in referencia and not absoluto.intersection(referencia)
        ):
            motivos.append("Valor da saída diverge do valor registrado nas categorias.")

    marcador = valores[colunas.status]
    status = _normalizar(marcador)
    if status in _CONFIRMADO and realizado is None:
        motivos.append("Marcado como pago ou recebido sem valor realizado.")
    if marcador is None and realizado is not None:
        motivos.append("Valor realizado sem marcação de baixa.")
    if marcador is not None and status not in _CONFIRMADO:
        motivos.append("Marcação de baixa não reconhecida.")

    return _Registro(
        f"historico-{ano}-{mes:02d}-{numero}", aba, numero, ano, mes, data, descricao, tipo,
        previsto, realizado, origem, _originais(originais, valores, colunas), motivos,
    )


def _linhas(aba, cache, periodo: tuple[int, int, str], origem: str):
    colunas = None
    numero_cabecalho = 0
    linhas = zip(aba.iter_rows(), cache.iter_rows(values_only=True), strict=True)
    for numero, (original, cached) in enumerate(linhas, 1):
        valores = tuple(celula.value for celula in original)
        if colunas is None:
            colunas = _Colunas.ler(valores)
            numero_cabecalho = numero
            if colunas is None and numero >= 15:
                break
            continue

        largura = max(len(original), len(colunas.cabecalhos))
        valores = tuple(
            cached[indice] if original[indice].data_type == "f" else original[indice].value
            for indice in range(len(original))
        ) + (None,) * (largura - len(original))
        descricao = _normalizar(valores[colunas.descricao])
        data_original = valores[colunas.data]
        dinheiro = (*colunas.receita, *colunas.despesa, *colunas.categorias)
        if descricao in _ABERTURAS or descricao in _RESUMOS:
            continue
        if any(_normalizar(valores[indice]) in _RESUMOS for indice in dinheiro) and not (
            descricao or data_original
        ):
            break
        sem_identificacao = valores[colunas.descricao] is None and data_original is None
        tem_valores = any(indice < len(original) and original[indice].value is not None for indice in dinheiro)
        if sem_identificacao and not tem_valores:
            continue
        if (numero == numero_cabecalho + 1 and not descricao and not tem_valores
                and _normalizar(valores[colunas.status]) in _CONFIRMADO):
            continue
        if sem_identificacao and all(
            indice < len(original) and original[indice].data_type == "f"
            and re.match(r"^=(SUM|SUBTOTAL|SOMA)\(", str(original[indice].value), re.I)
            for indice in (colunas.receita[0], colunas.despesa[0])
        ):
            break

        # As linhas sem algumas colunas têm o mesmo significado de células vazias.
        originais = original + (EMPTY_CELL,) * (largura - len(original))
        yield _avaliar(valores, originais, colunas, periodo, numero, origem)

    if colunas is None:
        raise ValueError(f"Cabeçalhos do fluxo de caixa ausentes na aba {aba.title}.")


def _marcar_duplicatas(registros: list[_Registro]) -> None:
    grupos = defaultdict(list)
    for registro in registros:
        valor = registro.previsto if registro.previsto is not None else registro.realizado
        if registro.data is not None and registro.descricao and registro.tipo and valor is not None:
            chave = (registro.data, _normalizar(registro.descricao), registro.tipo, valor)
            grupos[chave].append(registro)

    for grupo in grupos.values():
        if len(grupo) > 1:
            for registro in grupo:
                outras = ", ".join(f"{outro.aba}!{outro.linha}" for outro in grupo if outro.id != registro.id)
                registro.motivos.append(f"Possível duplicata em {outras}.")


def ler_historico(caminho: Path) -> Base:
    """Devolve os lançamentos inequívocos e as linhas a revisar, sem salvar a fonte."""
    livro = load_workbook(caminho, read_only=True, keep_links=False)
    try:
        periodos = _periodos(livro.sheetnames)
        cache = load_workbook(caminho, read_only=True, data_only=True, keep_links=False)
        try:
            registros = []
            for periodo in periodos:
                aba = periodo[2]
                registros.extend(_linhas(livro[aba], cache[aba], periodo, caminho.name))
        finally:
            cache.close()
    finally:
        livro.close()

    _marcar_duplicatas(registros)
    return Base(
        [classificar_legado(registro.lancamento()) for registro in registros if not registro.motivos],
        [registro.pendencia() for registro in registros if registro.motivos],
    )
