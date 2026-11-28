"""Configuração privada do arquivo .env ao lado do programa."""

import sys
from pathlib import Path


def ler_env(pasta=None):
    if pasta is None:
        pasta = (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False)
                 else Path(__file__).resolve().parents[1])
    try:
        linhas = (pasta / ".env").read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        return {}
    valores = {}
    for linha in linhas:
        nome, separador, valor = linha.partition("=")
        nome = nome.strip()
        if separador and nome.isidentifier():
            valor = valor.strip()
            if len(valor) >= 2 and valor[:1] in ('"', "'") and valor[-1] == valor[0]:
                valor = valor[1:-1]
            valores[nome] = valor
    return valores
