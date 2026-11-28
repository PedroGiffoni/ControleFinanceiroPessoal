"""Valores informados pelo usuário, convertidos para centavos inteiros."""

import re
from decimal import Decimal


def centavos(texto: str) -> int:
    texto = texto.removeprefix("R$").strip().replace("−", "-")
    if re.fullmatch(r"-?(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d{1,2})?", texto):
        texto = texto.replace(".", "").replace(",", ".")
    elif not re.fullmatch(r"-?\d+\.\d{1,2}", texto):
        raise ValueError("Informe um valor com até duas casas decimais, como 123,45.")
    return int(Decimal(texto) * 100)
