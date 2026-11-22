"""Importa o histórico de 2025 e 2026 para a base operacional."""

import argparse
from collections import Counter
from dataclasses import replace
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from zipfile import BadZipFile

from controle_financeiro.dados import Base, Lancamento, Pendencia, Repositorio, caminho_padrao
from controle_financeiro.migracao import ler_historico


def incorporar(base: Base, historico: Base) -> Counter:
    originais = {registro.id: registro.dados_originais for registro in base.lancamentos}
    revisoes = {registro.id: registro.dados_originais for registro in base.pendencias}
    novos = Counter()
    for registro in (*historico.lancamentos, *historico.pendencias):
        if registro.id in originais or registro.id in revisoes:
            if registro.dados_originais in (originais.get(registro.id), revisoes.get(registro.id)):
                continue
            versao = sha256(registro.dados_originais.encode()).hexdigest()[:16]
            novo_id = f"{registro.id}-{versao}"
            if novo_id in revisoes:
                continue
            motivo = "A linha mudou desde a importação anterior. Conferir com a versão já registrada."
            if isinstance(registro, Pendencia):
                registro = replace(registro, id=novo_id, motivos=f"{motivo} {registro.motivos}")
            else:
                registro = Pendencia(
                    novo_id, registro.aba, registro.linha, registro.data.year,
                    registro.data.month, registro.data, registro.descricao, motivo,
                    registro.origem, registro.dados_originais,
                )
        if isinstance(registro, Lancamento):
            base.lancamentos.append(registro)
            originais[registro.id] = registro.dados_originais
            novos[registro.data.year, "importados"] += 1
        else:
            base.pendencias.append(registro)
            revisoes[registro.id] = registro.dados_originais
            novos[registro.ano, "em revisão"] += 1
    return novos


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("planilha", type=Path, help="XLSX histórico de 2025 e 2026")
    parser.add_argument("--base", type=Path, default=caminho_padrao(), help="XLSX operacional")
    args = parser.parse_args()
    repo = Repositorio(args.base)
    try:
        origem = args.planilha.resolve(strict=True)
        if origem == repo.caminho:
            raise ValueError("A planilha de origem e a base operacional devem ser arquivos diferentes.")
        historico = ler_historico(origem)
        with repo.bloqueio():
            base = repo.carregar()
            novos = incorporar(base, historico)
            if novos:
                if repo.caminho.exists():
                    instante = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                    backup = repo.caminho.parent / "backups" / f"pré-importação-{instante}.xlsx"
                    repo.criar_backup(backup)
                repo.salvar(base)
    except (OSError, ValueError, BadZipFile) as erro:
        parser.exit(1, f"Importação interrompida: {erro}\n")

    for ano in (2025, 2026):
        print(f"{ano}: {novos[ano, 'importados']} novos lançamentos, "
              f"{novos[ano, 'em revisão']} novas linhas em revisão.")
    print(f"Base operacional: {repo.caminho}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
