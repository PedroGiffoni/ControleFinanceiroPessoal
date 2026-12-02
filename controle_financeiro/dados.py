"""Persistência do XLSX operacional, independente da interface gráfica."""

from __future__ import annotations

import os
import shutil
import sys
from contextlib import contextmanager
from dataclasses import MISSING, astuple, dataclass, field, fields
from datetime import date, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TYPE_CHECKING, get_args, get_type_hints

from openpyxl import Workbook, load_workbook

if TYPE_CHECKING:
    from .acordos import ParcelaAcordo, VinculoAcordo
    from .cartoes import Cartao, CicloCartao, CompraCartao, PagamentoFatura, ParcelaCartao
    from .fluxo import Recorrencia


@dataclass(frozen=True)
class Lancamento:
    id: str
    tipo: str
    descricao: str
    data: date
    previsto_centavos: int | None
    realizado_centavos: int | None
    status: str
    aba: str = ""
    linha: int | None = None
    origem: str = ""
    dados_originais: str = ""
    data_baixa: date | None = None
    data_compra: date | None = None
    categoria: str = ""
    essencial: bool | None = None
    tags: str = ""
    forma: str = ""
    motivo: str = ""
    juros_centavos: int = 0
    recorrencia_id: str = ""
    cancelado: bool = False
    cartao_id: str = ""
    renegociado_centavos: int = 0
    conta_id: str = ""

    @property
    def previsto_liquido_centavos(self) -> int | None:
        if self.previsto_centavos is None:
            return None
        return self.previsto_centavos - self.renegociado_centavos


@dataclass(frozen=True)
class Pendencia:
    id: str
    aba: str
    linha: int
    ano: int
    mes: int
    data: date | None
    descricao: str
    motivos: str
    origem: str
    dados_originais: str
    decisao: str = ""


@dataclass(frozen=True)
class Abertura:
    data: date
    saldo_centavos: int


@dataclass(frozen=True)
class MovimentoInvestimento:
    id: str
    tipo: str
    descricao: str
    data: date
    valor_centavos: int


@dataclass(frozen=True)
class LimiteCategoria:
    id: str
    mes: date
    categoria: str
    valor_centavos: int


@dataclass(frozen=True)
class Conta:
    id: str
    nome: str
    data: date
    abertura_centavos: int


@dataclass(frozen=True)
class Transferencia:
    id: str
    origem: str
    destino: str
    data: date
    valor_centavos: int


@dataclass(frozen=True)
class Conciliacao:
    id: str
    referencia: str
    conta_id: str


@dataclass
class Base:
    lancamentos: list[Lancamento] = field(default_factory=list)
    pendencias: list[Pendencia] = field(default_factory=list)
    abertura: Abertura | None = None
    recorrencias: list[Recorrencia] = field(default_factory=list)
    cartoes: list[Cartao] = field(default_factory=list)
    compras: list[CompraCartao] = field(default_factory=list)
    parcelas: list[ParcelaCartao] = field(default_factory=list)
    pagamentos_fatura: list[PagamentoFatura] = field(default_factory=list)
    ciclos_cartao: list[CicloCartao] = field(default_factory=list)
    investimentos: list[MovimentoInvestimento] = field(default_factory=list)
    vinculos_acordo: list[VinculoAcordo] = field(default_factory=list)
    parcelas_acordo: list[ParcelaAcordo] = field(default_factory=list)
    limites: list[LimiteCategoria] = field(default_factory=list)
    contas: list[Conta] = field(default_factory=list)
    transferencias: list[Transferencia] = field(default_factory=list)
    conciliacoes: list[Conciliacao] = field(default_factory=list)


def caminho_padrao() -> Path:
    if getattr(sys, "frozen", False):
        return Path(os.environ["LOCALAPPDATA"]) / "ControleFinanceiro" / "Controle Financeiro.xlsx"
    return Path(__file__).resolve().parents[1] / "dados" / "Controle Financeiro.xlsx"


def _abas_operacionais():
    from .cartoes import Cartao, CompraCartao, PagamentoFatura, ParcelaCartao
    from .fluxo import Recorrencia

    return (
        ("Recorrências", "recorrencias", Recorrencia),
        ("Cartões", "cartoes", Cartao),
        ("Compras", "compras", CompraCartao),
        ("Parcelas", "parcelas", ParcelaCartao),
        ("Pagamentos de fatura", "pagamentos_fatura", PagamentoFatura),
    )


ABAS_PLANEJAMENTO = (
    ("Limites mensais", "limites", LimiteCategoria),
    ("Contas", "contas", Conta),
    ("Transferências", "transferencias", Transferencia),
    ("Conciliações", "conciliacoes", Conciliacao),
)


def _ler_registros(planilha, modelo, colunas_originais: int | None = None):
    campos = fields(modelo)
    colunas = tuple(campo.name for campo in campos[:colunas_originais])
    tipos = get_type_hints(modelo)
    linhas = planilha.values
    cabecalho = next(linhas, ())
    if modelo is Lancamento and colunas_originais is None and cabecalho in (colunas[:-1], colunas[:-2], colunas[:-3]):
        colunas_originais = len(cabecalho)
        colunas = cabecalho
    coluna_nova = colunas[-1:] == ("cartao_id",) or (
        planilha.title == "Pagamentos de fatura" and colunas[-1:] == ("parcela_id",)
    )
    if colunas_originais is None and coluna_nova and cabecalho == colunas[:-1]:
        colunas_originais = len(cabecalho)
        colunas = cabecalho
    if cabecalho != colunas:
        raise ValueError(f"Colunas inválidas na aba {planilha.title}.")
    registros = []
    ids = set()
    for linha in linhas:
        if all(valor is None for valor in linha):
            continue
        valores = dict(zip(colunas, linha, strict=True))
        identificador = valores.get("id")
        if "id" in colunas and (not identificador or identificador in ids):
            raise ValueError(f"ID ausente ou duplicado na aba {planilha.title}.")
        for campo in campos[:colunas_originais]:
            valor = valores[campo.name]
            tipo = tipos[campo.name]
            aceitos = get_args(tipo) or (tipo,)
            if isinstance(valor, datetime) and date in aceitos:
                valor = valor.date()
            if valor is None and str in aceitos:
                valor = campo.default if campo.default is not MISSING else ""
            if type(valor) not in aceitos:
                raise ValueError(f"Campo {campo.name} inválido na aba {planilha.title}.")
            valores[campo.name] = valor
        if modelo is Lancamento:
            if valores["tipo"] not in {"Receita", "Despesa"}:
                raise ValueError("Tipo de lançamento inválido.")
        ids.add(identificador)
        registros.append(modelo(**valores))
    return registros


def _ler_base(caminho: Path) -> Base:
    from .acordos import ParcelaAcordo, VinculoAcordo
    from .cartoes import CicloCartao

    livro = load_workbook(caminho, read_only=True)
    try:
        try:
            versao = next(livro["Metadados"].values, ())
            if versao == ("versão", 1):
                from .migracao import classificar_legado

                return Base(
                    [classificar_legado(item) for item in _ler_registros(livro["Lançamentos"], Lancamento, 11)],
                    _ler_registros(livro["Revisão"], Pendencia, 10),
                )
            if versao != ("versão", 2):
                raise ValueError("Versão do XLSX operacional incompatível.")
            aberturas = _ler_registros(livro["Saldo inicial"], Abertura)
            if len(aberturas) > 1:
                raise ValueError("O XLSX tem mais de um saldo inicial.")
            return Base(
                _ler_registros(livro["Lançamentos"], Lancamento),
                _ler_registros(livro["Revisão"], Pendencia),
                abertura=aberturas[0] if aberturas else None,
                ciclos_cartao=_ler_registros(livro["Ciclos de cartão"], CicloCartao)
                if "Ciclos de cartão" in livro else [],
                investimentos=_ler_registros(livro["Investimentos"], MovimentoInvestimento)
                if "Investimentos" in livro else [],
                vinculos_acordo=_ler_registros(livro["Origens de acordos"], VinculoAcordo)
                if "Origens de acordos" in livro else [],
                parcelas_acordo=_ler_registros(livro["Parcelas de acordos"], ParcelaAcordo)
                if "Parcelas de acordos" in livro else [],
                **{campo: _ler_registros(livro[nome], modelo) for nome, campo, modelo in _abas_operacionais()},
                **{campo: _ler_registros(livro[nome], modelo) if nome in livro else []
                   for nome, campo, modelo in ABAS_PLANEJAMENTO},
            )
        except KeyError as erro:
            raise ValueError("O arquivo não contém todas as abas do XLSX operacional.") from erro
    finally:
        livro.close()


def _escrever_aba(livro, nome, modelo, registros):
    aba = livro.create_sheet(nome)
    aba.append([campo.name for campo in fields(modelo)])
    for registro in registros:
        aba.append(astuple(registro))
        for celula in aba[aba.max_row]:
            if isinstance(celula.value, str):
                celula.data_type = "s"
    aba.freeze_panes = "C2"
    aba.auto_filter.ref = aba.dimensions


class Repositorio:
    def __init__(self, caminho: Path):
        self.caminho = Path(caminho).expanduser().resolve()

    @contextmanager
    def bloqueio(self):
        """Serializa a leitura e a escrita de um mesmo arquivo entre processos."""
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        trava = self.caminho.with_suffix(".lock")
        with trava.open("a+b") as arquivo:
            arquivo.seek(0)
            try:
                if os.name == "nt":
                    from msvcrt import LK_NBLCK, locking

                    locking(arquivo.fileno(), LK_NBLCK, 1)
                else:
                    from fcntl import LOCK_EX, LOCK_NB, flock

                    flock(arquivo.fileno(), LOCK_EX | LOCK_NB)
            except OSError as erro:
                raise OSError("A base já está aberta em outro processo.") from erro
            yield

    def carregar(self) -> Base:
        try:
            return _ler_base(self.caminho)
        except FileNotFoundError:
            return Base()

    def salvar(self, base: Base):
        from .cartoes import CicloCartao

        livro = Workbook()
        metadados = livro.active
        metadados.title = "Metadados"
        metadados.append(("versão", 2))
        _escrever_aba(livro, "Lançamentos", Lancamento, base.lancamentos)
        _escrever_aba(livro, "Revisão", Pendencia, base.pendencias)
        _escrever_aba(livro, "Saldo inicial", Abertura, [base.abertura] if base.abertura else [])
        for nome, campo, modelo in _abas_operacionais():
            _escrever_aba(livro, nome, modelo, getattr(base, campo))
        _escrever_aba(livro, "Ciclos de cartão", CicloCartao, base.ciclos_cartao)
        _escrever_aba(livro, "Investimentos", MovimentoInvestimento, base.investimentos)
        from .acordos import ParcelaAcordo, VinculoAcordo
        _escrever_aba(livro, "Origens de acordos", VinculoAcordo, base.vinculos_acordo)
        _escrever_aba(livro, "Parcelas de acordos", ParcelaAcordo, base.parcelas_acordo)
        for nome, campo, modelo in ABAS_PLANEJAMENTO:
            _escrever_aba(livro, nome, modelo, getattr(base, campo))
        livro.active = 1
        self._substituir(self.caminho, livro.save, base)

    def criar_backup(self, destino: Path):
        destino = Path(destino).expanduser().resolve()
        self._copiar_validado(self.caminho, destino)

    def restaurar(self, origem: Path) -> Base:
        origem = Path(origem).expanduser().resolve()
        return self._copiar_validado(origem, self.caminho)

    def _copiar_validado(self, origem: Path, destino: Path) -> Base:
        if origem == destino:
            raise ValueError("Escolha um arquivo diferente da base operacional.")
        return self._substituir(destino, lambda temporario: shutil.copyfile(origem, temporario))

    @staticmethod
    def _substituir(destino: Path, escrever, esperado: Base | None = None) -> Base:
        destino.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(suffix=".xlsx", dir=destino.parent, delete=False) as arquivo:
            temporario = Path(arquivo.name)
        try:
            escrever(temporario)
            validado = _ler_base(temporario)
            if esperado is not None and validado != esperado:
                raise ValueError("O arquivo gravado diverge dos registros em memória.")
            with temporario.open("r+b") as arquivo:
                os.fsync(arquivo.fileno())
            os.replace(temporario, destino)
            return validado
        finally:
            temporario.unlink(missing_ok=True)
