from controle_financeiro import config_local, gemini


def test_gemini_le_env_da_pasta_do_projeto(tmp_path, monkeypatch):
    monkeypatch.setattr(config_local, "__file__", str(tmp_path / "controle_financeiro" / "config_local.py"))
    monkeypatch.setenv("GEMINI_API_KEY", "nao-usar")
    assert not gemini.chave_gemini()
    arquivo = tmp_path / ".env"
    arquivo.write_text('# Configuração local\nGEMINI_API_KEY="chave-ficticia"\n', encoding="utf-8-sig")
    assert gemini.chave_gemini() == "chave-ficticia"
    arquivo.write_text("GEMINI_API_KEY=\n", encoding="utf-8")
    assert not gemini.chave_gemini()


def test_redacao_mantem_total_local_e_recusa_valor_inventado():
    original = "Gastos em mercado: R$ 95,00"
    valores = {"[[V0]]": "R$ 95,00"}
    assert gemini.validar_redacao("Em mercado, você gastou [[V0]].", original, valores) == (
        "Em mercado, você gastou R$ 95,00."
    )
    assert gemini.validar_redacao("Você gastou R$ 100,00.", original, valores) == original
