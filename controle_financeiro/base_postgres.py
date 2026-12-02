"""Persiste o XLSX operacional em uma transação do Postgres."""

from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from .dados import Repositorio


class _BaseTransacional(Repositorio):
    def __init__(self, caminho, conexao):
        super().__init__(caminho)
        self.conexao = conexao

    def salvar(self, base):
        super().salvar(base)
        self.conexao.execute(
            "UPDATE conta_certa.base_operacional SET arquivo = %s WHERE id = 1",
            (self.caminho.read_bytes(),),
        )


def abrir_postgres(url):
    import psycopg

    @contextmanager
    def abrir():
        try:
            with psycopg.connect(url, connect_timeout=10) as conexao, TemporaryDirectory() as pasta:
                registro = conexao.execute(
                    "SELECT arquivo FROM conta_certa.base_operacional WHERE id = 1 FOR UPDATE"
                ).fetchone()
                if registro is None:
                    raise OSError("Base remota ainda não inicializada.")
                caminho = Path(pasta) / "conta-certa.xlsx"
                if registro[0] is not None:
                    caminho.write_bytes(registro[0])
                yield _BaseTransacional(caminho, conexao)
        except psycopg.Error as erro:
            raise OSError("Falha ao acessar a base remota.") from erro

    return abrir
