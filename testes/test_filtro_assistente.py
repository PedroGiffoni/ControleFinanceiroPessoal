from datetime import date

from controle_financeiro.assistente import Consulta, responder
from controle_financeiro.dados import Base, Lancamento


def test_continuacao_mensal_mantem_categoria_mesmo_se_gemini_reescrever_sem_filtro():
    categoria = "Alimentação em casa"
    outubro = date(2026, 10, 10)
    novembro = date(2026, 11, 10)
    base = Base(lancamentos=[
        Lancamento("1", "Despesa", "Alimentos", novembro, 14000, 14000, "Pago", categoria=categoria),
        Lancamento("2", "Despesa", "Alimentos", outubro, 9500, 9500, "Pago", categoria=categoria),
        Lancamento("3", "Despesa", "Outra despesa", outubro, 290000, 290000, "Pago", categoria="Dívidas"),
    ])
    atual = Consulta(2026, 11)
    _, anterior = responder(base, "alimentacao em casa", atual)
    resposta, outubro_consulta = responder(
        base, "gastos em outubro de 2026", atual, anterior, original="E no mês anterior?",
    )
    assert outubro_consulta.mes == 10
    assert outubro_consulta.categoria == categoria
    assert "R$ 95,00" in resposta
    assert "R$ 2.995,00" not in resposta
    _, setembro = responder(base, "No mês anterior?", atual, outubro_consulta)
    assert (setembro.mes, setembro.categoria) == (9, categoria)


def test_supermercado_nao_vira_total_quando_gemini_omite_filtro():
    dia = date(2026, 11, 10)
    base = Base(lancamentos=[
        Lancamento("1", "Despesa", "Supermercado Central", dia, 12000, 12000, "Pago",
                   categoria="Alimentação em casa"),
        Lancamento("2", "Despesa", "Cesta de frutas", dia, 8000, 8000, "Pago",
                   categoria="Alimentação em casa"),
        Lancamento("3", "Despesa", "Energia", dia, 30000, 30000, "Pago",
                   categoria="Moradia e contas da casa"),
    ])
    atual = Consulta(2026, 11)
    pergunta = "quanto gastei em supermercado esse mes?"
    for normalizada in (pergunta, "gastos em novembro de 2026"):
        resposta, _ = responder(base, normalizada, atual, original=pergunta)
        assert "Você gastou R$ 120,00 em supermercado" in resposta
    base.lancamentos.pop(0)
    resposta, _ = responder(base, pergunta, atual)
    assert "Não encontrei gastos identificados como supermercado" in resposta
    total, _ = responder(base, "quanto gastei em novembro de 2026?", atual)
    assert "R$ 380,00" in total
