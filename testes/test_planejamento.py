from datetime import date

from openpyxl import load_workbook

from controle_financeiro.agente_telegram import AgenteTelegram
from controle_financeiro.cartoes import Cartao, registrar_compra
from controle_financeiro.dados import Abertura, Base, Conta, Lancamento, LimiteCategoria, Repositorio, Transferencia
from controle_financeiro.planejamento import conciliar, ler_extrato, projetar, responder_planejamento, saldo_conta


def test_limite_e_projecao_consideram_pendencias_sem_duplicar_realizados():
    inicio = date(2026, 11, 1)
    hoje = date(2026, 11, 2)
    fim = date(2026, 11, 30)
    base = Base(
        abertura=Abertura(inicio, 13000),
        limites=[LimiteCategoria("l", inicio, "Transporte", 20000)],
        lancamentos=[
            Lancamento("pago", "Despesa", "Ônibus", inicio, 5000, 5000, "Pago",
                       data_baixa=inicio, categoria="Transporte"),
            Lancamento("previsto", "Despesa", "Combustível", date(2026, 11, 3), 9000, None,
                       "Previsto", categoria="Transporte"),
        ],
    )
    dias = projetar(base, inicio, fim, hoje)
    assert dias[0][2] == 8000
    assert dias[-1][2] == -1000
    assert "excede o limite em R$ 10,00" in responder_planejamento(
        base, "R$ 70,00 cabe no orçamento de transporte?", inicio,
    )


def test_extrato_baixa_fatura_uma_vez_e_mantem_transferencia_fora_do_caixa(tmp_path):
    dia = date(2026, 11, 1)
    conta = Conta("corrente", "Corrente", dia, 20000)
    carteira = Conta("carteira", "Carteira", dia, 0)
    base = Base(abertura=Abertura(dia, 20000), contas=[conta, carteira],
                cartoes=[Cartao("cartao", "Nubank", 18, 25)],
                transferencias=[Transferencia("t", conta.id, carteira.id, dia, 1000)])
    base = registrar_compra(base, cartao_id="cartao", descricao="Mercado", data_compra=dia,
                           valor_centavos=4500, quantidade_parcelas=1)
    extrato = tmp_path / "extrato.csv"
    extrato.write_text("data;descricao;valor;id\n2026-11-20;Pagamento de fatura;-45,00;abc\n", encoding="utf-8")
    linhas = ler_extrato(extrato, conta.id)
    decisoes = [(linhas[0], ("cartao", date(2026, 11, 25)))]
    nova = conciliar(base, conta, decisoes)
    assert conciliar(nova, conta, decisoes) == nova
    assert len(nova.pagamentos_fatura) == 1
    assert not nova.lancamentos
    assert saldo_conta(nova, conta, date(2026, 11, 30)) == 14500
    assert saldo_conta(nova, carteira, date(2026, 11, 30)) == 1000
    assert projetar(nova, dia, date(2026, 11, 30), dia)[-1][2] == 15500
    repo = Repositorio(tmp_path / "base.xlsx")
    repo.salvar(nova)
    assert repo.carregar() == nova


def test_base_anterior_sem_coluna_de_conta(tmp_path):
    repo = Repositorio(tmp_path / "antigo.xlsx")
    base = Base(lancamentos=[Lancamento("x", "Receita", "Salário", date(2026, 11, 1), 100, None, "Previsto")])
    repo.salvar(base)
    livro = load_workbook(repo.caminho)
    aba = livro["Lançamentos"]
    aba.delete_cols(aba.max_column)
    for nome in ("Contas", "Transferências", "Conciliações", "Limites mensais"):
        del livro[nome]
    livro.save(repo.caminho)
    livro.close()
    assert repo.carregar() == base


def test_compra_telegram_respeita_fechamento_exige_confirmacao_e_evitar_repeticao():
    hoje = date(2026, 11, 19)
    bases = [Base(cartoes=[Cartao("n", "Nubank", 18, 25)])]
    bot = AgenteTelegram(123, "t", lambda: bases[-1], lambda nova: bases.append(nova) or True)
    texto = "/compra 300,00; Tênis; Nubank; 3; hoje; Compras pessoais e presentes"
    assert "25/12/2026" in bot._responder(texto, 42, hoje, None)
    assert not bases[-1].compras
    bot._responder("/confirmar 42", 43, hoje, None)
    assert len(bases[-1].parcelas) == 3
    bot._responder(texto, 42, hoje, None)
    assert bot._responder("/confirmar 42", 44, hoje, None) == "Essa compra já está registrada."
    assert len(bases[-1].compras) == 1
