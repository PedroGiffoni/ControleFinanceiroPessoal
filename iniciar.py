
import sys
from pathlib import Path


if not getattr(sys, "frozen", False):
    dependencias = Path(__file__).resolve().parent / ".deps"
    if dependencias.is_dir():
        sys.path.insert(0, str(dependencias))

from controle_financeiro.janela import main


if __name__ == "__main__":
    raise SystemExit(main())
