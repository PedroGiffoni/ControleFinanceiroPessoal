"""Atalho de inicialização do Windows para o usuário atual."""

import ctypes
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4


def atalho_inicializacao() -> Path:
    if os.name != "nt":
        raise OSError("A abertura ao iniciar a sessão está disponível somente no Windows.")
    diretorio = ctypes.create_unicode_buffer(260)
    csidl_startup = 7
    resultado = ctypes.windll.shell32.SHGetFolderPathW(None, csidl_startup, None, 0, diretorio)
    if resultado != 0:
        raise OSError("O Windows não informou a pasta de inicialização do usuário.")
    return Path(diretorio.value) / "Controle Financeiro Pessoal.lnk"


def configurar_inicializacao(destino: Path, base: Path, ativar: bool):
    if not ativar:
        destino.unlink(missing_ok=True)
        return

    if not getattr(sys, "frozen", False):
        raise OSError("Use o executável empacotado para configurar a abertura automática.")
    executavel = Path(sys.executable).resolve()
    argumentos = ["--base", str(base.resolve())]

    temporario = destino.with_name(f"{uuid4().hex}.lnk")
    ambiente = dict(os.environ)
    ambiente.update({
        "CF_ATALHO": str(temporario),
        "CF_EXECUTAVEL": str(executavel),
        "CF_ARGUMENTOS": subprocess.list2cmdline(argumentos),
        "CF_PASTA": str(executavel.parent),
    })
    comando = (
        "$ErrorActionPreference = 'Stop'; "
        "$shell = New-Object -ComObject WScript.Shell; "
        "$atalho = $shell.CreateShortcut($env:CF_ATALHO); "
        "$atalho.TargetPath = $env:CF_EXECUTAVEL; "
        "$atalho.Arguments = $env:CF_ARGUMENTOS; "
        "$atalho.WorkingDirectory = $env:CF_PASTA; "
        "$atalho.Save()"
    )
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        processo = subprocess.run(
            [str(powershell), "-NoProfile", "-NonInteractive", "-Command", comando],
            env=ambiente, capture_output=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if processo.returncode != 0 or not temporario.is_file():
            raise OSError("O Windows não conseguiu criar o atalho de inicialização.")
        os.replace(temporario, destino)
    except subprocess.TimeoutExpired as erro:
        raise OSError("O Windows demorou demais para criar o atalho de inicialização.") from erro
    finally:
        temporario.unlink(missing_ok=True)
