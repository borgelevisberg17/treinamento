"""CLI principal para testar wordlists em arquivos ZIP da pasta targets/."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import List

from src.wordlist_builder import iter_wordlist_batches
from src.zip_engine import search_archive


def resolve_paths(explicit: List[Path], default_dir: Path, pattern: str) -> List[Path]:
    """Retorna os caminhos informados via CLI ou busca automaticamente na pasta padrão."""
    if explicit:
        return explicit
    return sorted(default_dir.glob(pattern))


def main() -> None:
    """Orquestra a leitura dos alvos, geração de lotes e verificação de senhas."""
    parser = argparse.ArgumentParser(description="Verifica senhas de arquivos ZIP usando wordlists.")
    parser.add_argument(
        "-t",
        "--target",
        type=Path,
        action="append",
        default=[],
        help="Arquivo .zip alvo (padrão: todos em targets/).",
    )
    parser.add_argument(
        "-w",
        "--wordlist",
        type=Path,
        action="append",
        default=[],
        help="Arquivo .txt de wordlist (padrão: todos em wordlists/).",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("output"),
        help="Pasta de saída para extrair o arquivo quando a senha for encontrada.",
    )
    parser.add_argument(
        "--no-extract",
        action="store_true",
        help="Não extrair os arquivos ao encontrar a senha.",
    )
    parser.add_argument(
        "--mutate",
        action="store_true",
        help="Gerar variações (maiúsculas/minúsculas, sem acento e sufixos comuns).",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=250_000,
        help="Quantidade de senhas por lote enviado ao motor paralelo.",
    )
    args = parser.parse_args()

    # Resolve automaticamente os arquivos .zip em targets/ e as listas .txt em wordlists/
    targets = resolve_paths(args.target, Path("targets"), "*.zip")
    wordlists = resolve_paths(args.wordlist, Path("wordlists"), "*.txt")

    if not targets:
        raise SystemExit("Nenhum arquivo .zip encontrado em targets/.")
    if not wordlists:
        raise SystemExit("Nenhuma wordlist .txt encontrada em wordlists/.")

    # Define se o conteúdo encontrado será extraído para output/<nome_do_zip>/
    out_dir = None if args.no_extract else args.output

    # Executa a busca para cada arquivo ZIP encontrado
    for zip_path in targets:
        print(f"\n[TARGET] {zip_path} | Wordlists: {[w.name for w in wordlists]}")
        batches = iter_wordlist_batches(wordlists, batch_size=args.batch_size, mutate=args.mutate)
        search_archive(zip_path, batches, output_dir=out_dir)


if __name__ == "__main__":
    main()
