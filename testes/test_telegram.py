from datetime import date

from controle_financeiro.agente_telegram import AgenteTelegram
from controle_financeiro.dados import Abertura, Base, Lancamento


HOJE = date(2026, 11, 22)


def mensagem(texto, numero=123, tipo="private", evento=42):
    return {"update_id": evento, "message": {"from": {"id": numero}, "chat": {"id": numero, "type": tipo}, "text": texto}}


def test_autorizacao_confirmacao_e_saldo():
    bases = [Base(abertura=Abertura(HOJE, 10000))]
    agente = AgenteTelegram(123, "456", lambda: bases[-1], lambda b: bases.append(b) or True)
    assert agente.receber(mensagem("Paguei R$ 47,80 no mercado no Pix", 999), HOJE) is None
    assert agente.receber(mensagem("/saldo", tipo="group"), HOJE) is None
    assert "123" in agente.receber(mensagem("/id"), HOJE)[1]
    assert "/confirmar 42" in agente.receber(mensagem("Paguei R$ 47,80 no mercado no Pix"), HOJE)[1]
    assert not bases[-1].lancamentos
    agente.receber(mensagem("/confirmar 42", evento=43), HOJE)
    registro = bases[-1].lancamentos[0]
    assert registro.data_baixa == HOJE
    assert registro.realizado_centavos == 4780
    assert "R$ 52,20" in agente.receber(mensagem("/saldo"), HOJE)[1]
    agente.receber(mensagem("Paguei R$ 47,80 no mercado no Pix"), HOJE)
    assert "já está registrado" in agente.receber(mensagem("/confirmar 42", evento=43), HOJE)[1]
    assert len(bases[-1].lancamentos) == 1


def test_bloqueia_cartao_e_nao_perde_rascunho_quando_gravacao_falha():
    agente = AgenteTelegram(123, "456", Base, lambda _: False)
    assert "cartão" in agente.receber(mensagem("Paguei 300 no cartão em 3x"), HOJE)[1]
    agente.receber(mensagem("/gasto 12,50 Café"), HOJE)
    assert "continua pendente" in agente.receber(mensagem("/confirmar 42"), HOJE)[1]
    assert agente.rascunho is not None
    agente.receber(mensagem("/cancelar"), HOJE)
    assert agente.rascunho is None


def test_consultas_preservam_periodo_e_buscam_descricao():
    base = Base(lancamentos=[
        Lancamento("1", "Receita", "Salário", HOJE, 200000, 200000, "Recebido"),
        Lancamento("2", "Receita", "Reembolso", HOJE, 9505, 9505, "Recebido"),
        Lancamento("3", "Despesa", "Enel", HOJE, 21350, 21350, "Pago"),
        Lancamento("4", "Despesa", "Enel outubro", date(2026, 10, 22), 15000, 15000, "Pago"),
    ])
    agente = AgenteTelegram(123, "456", lambda: base, lambda _: False)
    assert "R$ 2.095,05" in agente.receber(mensagem("Quanto recebi este mês?"), HOJE)[1]
    detalhes = agente.receber(mensagem("Qual descrição dessas receitas?"), HOJE)[1]
    assert "Salário" in detalhes and "Reembolso" in detalhes and "Enel" not in detalhes
    resposta = agente.receber(mensagem("Quanto foi a conta de energia Enel esse mês?"), HOJE)[1]
    assert "R$ 213,50" in resposta and "22/11" in resposta and "Pago" in resposta
    assert "outubro" not in resposta
    assert "R$ 213,50" in agente.consultar("Quanto deu a fornecedora?", HOJE, 'gastos neste mês descricao: "Enel"')


def test_modelo_recebe_apenas_consultas_da_conta_autorizada():
    agente = AgenteTelegram(123, "456", Base, lambda _: False)
    pedidos = []

    def interpretar(texto, hoje):
        pedidos.append((texto, hoje))

    assert agente.receber(mensagem("Quais as entradas?", 999), HOJE, interpretar) is None
    assert "/confirmar" in agente.receber(mensagem("/gasto 23 Café"), HOJE, interpretar)[1]
    assert agente.receber(mensagem("Quais as entradas?"), HOJE, interpretar) is None
    assert pedidos == [("Quais as entradas?", HOJE)]
