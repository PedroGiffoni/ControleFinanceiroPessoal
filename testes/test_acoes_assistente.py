from datetime import date

import pytest

from controle_financeiro.acoes_assistente import pede_acao, preparar
from controle_financeiro.agente_telegram import AgenteTelegram
from controle_financeiro.dados import Base


HOJE = date(2026, 11, 27)


def test_fluxo_criar_editar_e_dar_baixa_sem_mexer_na_base_antes_de_confirmar():
    base = Base()
    receita = preparar(base, {"operacao": "receita", "descricao": "Salário", "valor": "1000,00"}, HOJE, "s")
    assert not base.lancamentos
    nova = receita.aplicar(base)
    edicao = preparar(nova, {"operacao": "editar", "alvo": "Salário", "valor": "1100,00"}, HOJE, "e")
    acertada = edicao.aplicar(nova)
    with pytest.raises(ValueError, match="mudou"):
        edicao.aplicar(acertada)
    baixa = preparar(acertada, {"operacao": "baixa", "alvo": "Salário"}, HOJE, "b")
    efetiva = baixa.aplicar(acertada).lancamentos[0]
    assert efetiva.realizado_centavos == 110000
    assert efetiva.data_baixa == HOJE
    assert acertada.lancamentos[0].data_baixa is None


def test_bloqueia_alvo_ambiguo_e_leitura_nao_vira_operacao():
    base = Base()
    dados = {"operacao": "despesa", "descricao": "Mercado", "valor": "20,00"}
    for codigo in ("1", "2"):
        base = preparar(base, dados, HOJE, codigo).aplicar(base)
    with pytest.raises(ValueError, match="único"):
        preparar(base, {"operacao": "baixa", "alvo": "Mercado"}, HOJE, "x")
    assert pede_acao("Dê baixa em Mercado")
    assert pede_acao("Recebi R$ 200 de presente")
    assert not pede_acao("Como registro uma despesa?")
    assert not pede_acao("Quanto gastei com mercado?")


def test_telegram_so_grava_operacao_apos_confirmacao_e_descarta_pedido_cancelado():
    bases = [Base()]
    agente = AgenteTelegram(1, "bot", lambda: bases[-1], lambda nova: bases.append(nova) or True)
    fila = []
    propor = lambda *args: fila.append(args)
    assert agente._responder("Recebi 100 de presente", 7, HOJE, None, propor) is None
    assert fila == [("Recebi 100 de presente", HOJE, 7)]
    agente._responder("/cancelar", 8, HOJE, None, propor)
    dados = {"operacao": "receita", "descricao": "Presente", "valor": "100", "liquidado": "sim"}
    assert agente.propor(dados, HOJE, 7) == ""
    assert agente._responder("Recebi 100 de presente", 9, HOJE, None, propor) is None
    assert "/confirmar 9" in agente.propor(dados, HOJE, 9)
    assert not bases[-1].lancamentos
    assert "Receita registrada" in agente._responder("/confirmar 9", 10, HOJE, None, propor)
    assert len(bases[-1].lancamentos) == 1
