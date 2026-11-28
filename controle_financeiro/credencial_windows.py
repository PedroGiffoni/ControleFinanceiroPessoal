"""Token do Telegram no Gerenciador de Credenciais do Windows."""

import ctypes
import sys
from ctypes import wintypes


DISPONIVEL = sys.platform == "win32"
_GENERICO = 1
_PERSISTIR_NESTE_PC = 2
_NAO_ENCONTRADO = 1168


class _Credencial(ctypes.Structure):
    _fields_ = [
        ("flags", wintypes.DWORD), ("tipo", wintypes.DWORD),
        ("alvo", wintypes.LPWSTR), ("comentario", wintypes.LPWSTR),
        ("ultima_gravacao", wintypes.FILETIME), ("tamanho", wintypes.DWORD),
        ("dados", ctypes.POINTER(ctypes.c_ubyte)), ("persistencia", wintypes.DWORD),
        ("contagem", wintypes.DWORD), ("atributos", ctypes.c_void_p),
        ("alias", wintypes.LPWSTR), ("usuario", wintypes.LPWSTR),
    ]


if DISPONIVEL:
    _api = ctypes.WinDLL("advapi32", use_last_error=True)
    _ponteiro = ctypes.POINTER(_Credencial)
    _api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(_ponteiro)]
    _api.CredWriteW.argtypes = [_ponteiro, wintypes.DWORD]
    _api.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    _api.CredFree.argtypes = [ctypes.c_void_p]
    _api.CredFree.restype = None


def ler(alvo: str) -> str:
    if not DISPONIVEL:
        return ""
    resultado = _ponteiro()
    if not _api.CredReadW(alvo, _GENERICO, 0, ctypes.byref(resultado)):
        erro = ctypes.get_last_error()
        if erro == _NAO_ENCONTRADO:
            return ""
        raise ctypes.WinError(erro)
    try:
        credencial = resultado.contents
        return ctypes.string_at(credencial.dados, credencial.tamanho).decode("utf-8")
    finally:
        _api.CredFree(resultado)


def salvar(alvo: str, token: str) -> None:
    dados = token.encode("utf-8")
    buffer = (ctypes.c_ubyte * len(dados)).from_buffer_copy(dados)
    credencial = _Credencial(tipo=_GENERICO, alvo=alvo, tamanho=len(dados), dados=buffer,
                            persistencia=_PERSISTIR_NESTE_PC, usuario="AnotaBot")
    if not _api.CredWriteW(ctypes.byref(credencial), 0):
        raise ctypes.WinError(ctypes.get_last_error())


def apagar(alvo: str) -> None:
    if DISPONIVEL and not _api.CredDeleteW(alvo, _GENERICO, 0):
        erro = ctypes.get_last_error()
        if erro != _NAO_ENCONTRADO:
            raise ctypes.WinError(erro)
