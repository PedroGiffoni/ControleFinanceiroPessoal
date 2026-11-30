"""Gera as capturas do README usando uma base temporária fictícia."""

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QSettings
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from controle_financeiro.dados import Abertura, Base, Lancamento, LimiteCategoria, Repositorio
from controle_financeiro.janela import Janela


def main():
    app = QApplication([])
    QFontDatabase.addApplicationFont("C:/Windows/Fonts/segoeui.ttf")
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    dados = []
    for mes in range(1, 13):
        for dia, tipo, descricao, categoria, valor in (
            (1, "Receita", "Salário", "Trabalho", 537500 + mes * 3650),
            (3, "Despesa", "Aluguel", "Moradia", 167000),
            (5, "Despesa", "Compras da semana", "Supermercado", 78400 + mes * 3950),
            (10, "Despesa", "Internet", "Contas da casa", 11990),
            (14, "Despesa", "Fotografia", "Educação", 19800 + (mes % 5) * 4200),
            (17, "Despesa", "Transporte", "Mobilidade", 18000 + mes * 1500),
            (20, "Receita", "Projeto de tradução", "Serviços", (mes % 4 + 1) * 27300),
            (24, "Despesa", "Conta de energia", "Contas da casa", 26100 + (mes % 3) * 5200),
        ):
            data = date(2026, mes, dia)
            pago = mes != 11 or dia < 22
            dados.append(Lancamento(
                f"{mes}-{dia}", tipo, descricao, data, valor, valor if pago else None,
                "Realizado" if pago else "Previsto", data_baixa=data if pago else None,
                categoria=categoria, forma="Pix",
            ))
    destino = Path(__file__).resolve().parent / "docs" / "prints"
    destino.mkdir(parents=True, exist_ok=True)
    mes_demo = date(2026, 11, 1)
    limites = [
        LimiteCategoria("mercado", mes_demo, "Supermercado", 135000),
        LimiteCategoria("moradia", mes_demo, "Moradia", 170000),
        LimiteCategoria("contas", mes_demo, "Contas da casa", 45000),
        LimiteCategoria("mobilidade", mes_demo, "Mobilidade", 32000),
    ]
    base = Base(dados, abertura=Abertura(date(2026, 1, 1), 163775), limites=limites)
    with TemporaryDirectory() as temp, patch("controle_financeiro.painel_telegram.ler_env", return_value={}):
        pasta = Path(temp)
        preferencias = QSettings(str(pasta / "demo.ini"), QSettings.Format.IniFormat)
        janela = Janela(Repositorio(pasta / "demo.xlsx"), base, preferencias)
        janela.resize(1480, 940)
        janela._definir_movimento(True)
        janela._aplicar_tema("escuro")
        janela.ano.setCurrentIndex(janela.ano.findData(2026))
        janela.mes.setCurrentIndex(10)
        janela.show()
        for aba, nome, tema in (
            (0, "lancamentos", "escuro"),
            (0, "lancamentos-grade", "claro"),
            (3, "dashboard", "escuro"),
            (janela.indice_planejamento, "planejamento", "claro"),
            (4, "assistente", "escuro"),
        ):
            janela._aplicar_tema(tema)
            if nome == "lancamentos-grade":
                janela.divisao_graficos.alternar()
                janela.divisao_filtros.alternar()
            elif nome == "dashboard":
                janela.divisao_filtros.alternar()
            janela.abas.setCurrentIndex(aba)
            app.processEvents()
            if not janela.grab().save(str(destino / f"{nome}.png")):
                raise OSError(f"Falha ao salvar a captura {nome}.")
        janela.close()


if __name__ == "__main__":
    main()
