"""CLI para gerar wordlists temáticas na pasta wordlists/ a partir de URLs (estilo CeWL)."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.wordlist_builder import DEFAULT_MEDICAL_URLS, extract_tokens_from_urls, save_wordlist


def main() -> None:
    """Analisa os argumentos da linha de comando e gera o arquivo de wordlist."""
    parser = argparse.ArgumentParser(description="Gera wordlist customizada em wordlists/.")
    parser.add_argument(
        "-o",
        "--out",
        type=Path,
        default=Path("wordlists/medicina.txt"),
        help="Caminho do arquivo .txt de saída.",
    )
    parser.add_argument(
        "-u",
        "--url",
        action="append",
        default=[],
        help="URL para extrair termos (pode repetir a flag várias vezes).",
    )
    parser.add_argument(
        "--min-len",
        type=int,
        default=3,
        help="Tamanho mínimo do token capturado.",
    )
    parser.add_argument(
        "--max-len",
        type=int,
        default=32,
        help="Tamanho máximo do token capturado.",
    )
    args = parser.parse_args()

    # Se nenhuma URL for informada, usa a lista padrão de artigos médicos em PT/EN
    urls = args.url if args.url else DEFAULT_MEDICAL_URLS
    print(f"[INFO] Coletando termos de {len(urls)} URL(s)...")

    # Baixa as páginas em paralelo, limpa o HTML e normaliza os tokens únicos
    tokens = extract_tokens_from_urls(urls, min_len=args.min_len, max_len=args.max_len)

    # Grava os termos ordenados e sem duplicatas no arquivo de destino
    count = save_wordlist(tokens, args.out)
    print(f"[OK] {count:,} palavras salvas em {args.out}")


if __name__ == "__main__":
    main()
