"""Exporta os lançamentos exibidos no Dashboard e os acordos do período."""

import csv
from html import escape
from pathlib import Path

from openpyxl import Workbook
from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument


def _texto_csv(valor):
    if isinstance(valor, str) and valor.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + valor
    return valor


def exportar(caminho, contexto, colunas, linhas, acordos):
    caminho = Path(caminho)
    cabecalho_acordos = ("Vencimento", "Descrição", "Principal", "Juros", "Saldo em aberto")
    if caminho.suffix.lower() == ".csv":
        with caminho.open("w", encoding="utf-8-sig", newline="") as arquivo:
            gravar = csv.writer(arquivo, delimiter=";")
            gravar.writerow(["Conta Certa", *map(_texto_csv, contexto)])
            gravar.writerow(colunas)
            gravar.writerows([_texto_csv(valor) for valor in linha] for linha in linhas)
            if acordos:
                gravar.writerow([])
                gravar.writerow(["Acordos do período"])
                gravar.writerow(cabecalho_acordos)
                gravar.writerows([_texto_csv(valor) for valor in linha] for linha in acordos)
    elif caminho.suffix.lower() == ".xlsx":
        livro = Workbook()
        resumo = livro.active
        resumo.title = "Filtros"
        for item in contexto:
            resumo.append([item])
            resumo.cell(resumo.max_row, 1).data_type = "s"
        for nome, cabecalho, registros in (("Lançamentos", colunas, linhas),
                                           ("Acordos", cabecalho_acordos, acordos)):
            aba = livro.create_sheet(nome)
            aba.append(cabecalho)
            for linha in registros:
                aba.append(linha)
                for celula in aba[aba.max_row]:
                    if isinstance(celula.value, str):
                        celula.data_type = "s"
            aba.freeze_panes = "A2"
            aba.auto_filter.ref = aba.dimensions
        livro.save(caminho)
    elif caminho.suffix.lower() == ".pdf":
        def tabela(cabecalho, registros):
            titulos = "".join(f"<th>{escape(str(celula))}</th>" for celula in cabecalho)
            corpo = "".join("<tr>" + "".join(f"<td>{escape(str(celula))}</td>" for celula in linha)
                            + "</tr>" for linha in registros)
            return f'<table border="1" cellspacing="0" cellpadding="4"><thead><tr>{titulos}</tr></thead>{corpo}</table>'

        pdf = QPdfWriter(str(caminho))
        pdf.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        pdf.setPageOrientation(QPageLayout.Orientation.Landscape)
        documento = QTextDocument()
        filtros = "".join(f"<p>{escape(item)}</p>" for item in contexto)
        conteudo = "<h1>Conta Certa · Dashboard</h1>" + filtros + tabela(colunas, linhas)
        if acordos:
            conteudo += "<h2>Acordos do período</h2>" + tabela(cabecalho_acordos, acordos)
        documento.setHtml(conteudo)
        documento.print_(pdf)
        del pdf
        if not caminho.is_file() or not caminho.stat().st_size:
            raise OSError("Não consegui gravar o PDF.")
    else:
        raise ValueError("Use a extensão .csv, .xlsx ou .pdf.")
