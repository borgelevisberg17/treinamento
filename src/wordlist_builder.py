"""Utilitários para construção, normalização e mutação de wordlists customizadas."""

from __future__ import annotations

import html
import re
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Iterable, Iterator, List, Sequence, Set

# Lista padrão de artigos da Wikipédia sobre medicina (PT e EN) usada no estilo CeWL
DEFAULT_MEDICAL_URLS = [
    "https://pt.wikipedia.org/wiki/Medicina",
    "https://pt.wikipedia.org/wiki/Lista_de_especialidades_m%C3%A9dicas",
    "https://pt.wikipedia.org/wiki/Anatomia_humana",
    "https://pt.wikipedia.org/wiki/Instrumento_cir%C3%BArgico",
    "https://pt.wikipedia.org/wiki/M%C3%A9dico",
    "https://pt.wikipedia.org/wiki/Hospital",
    "https://pt.wikipedia.org/wiki/Sa%C3%BAde",
    "https://pt.wikipedia.org/wiki/Juramento_de_Hip%C3%B3crates",
    "https://pt.wikipedia.org/wiki/Farmacologia",
    "https://pt.wikipedia.org/wiki/Cirurgia",
    "https://pt.wikipedia.org/wiki/Cardiologia",
    "https://pt.wikipedia.org/wiki/Neurologia",
    "https://pt.wikipedia.org/wiki/Pediatria",
    "https://pt.wikipedia.org/wiki/Diagn%C3%B3stico",
    "https://en.wikipedia.org/wiki/Medicine",
    "https://en.wikipedia.org/wiki/Glossary_of_medicine",
    "https://en.wikipedia.org/wiki/Outline_of_medicine",
    "https://en.wikipedia.org/wiki/Medical_terminology",
    "https://en.wikipedia.org/wiki/Physician",
    "https://en.wikipedia.org/wiki/List_of_medical_abbreviations",
    "https://en.wikipedia.org/wiki/List_of_surgical_instruments",
    "https://en.wikipedia.org/wiki/List_of_medical_specialties",
    "https://en.wikipedia.org/wiki/Hippocratic_Oath",
]

# Sufixos comuns aplicados quando a opção --mutate está ativada
COMMON_SUFFIXES = ("", "1", "123", "1234", "2024", "2025", "2026", "!", "@", "01")


def strip_accents(text: str) -> str:
    """Remove acentos e marcas diacríticas usando normalização Unicode NFD."""
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def _fetch_text(url: str) -> str:
    """Baixa o HTML de uma URL e devolve apenas o texto visível limpo."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
        # Remove blocos de script e CSS antes de limpar o restante das tags HTML
        raw = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
        raw = re.sub(r"<[^>]+>", " ", raw)
        return html.unescape(raw)
    except Exception as exc:
        print(f"[WARN] Ignorando {url}: {exc}")
        return ""


def extract_tokens_from_urls(
    urls: Sequence[str],
    min_len: int = 3,
    max_len: int = 32,
    include_ascii: bool = True,
) -> List[str]:
    """Baixa páginas em paralelo e extrai tokens únicos normalizados."""
    with ThreadPoolExecutor(max_workers=8) as pool:
        pages = list(pool.map(_fetch_text, urls))

    # Captura palavras alfanuméricas (com acentos, '_' e '-') dentro do limite de tamanho
    pattern = re.compile(rf"[A-Za-zÀ-ÿ0-9_-]{{{min_len},{max_len}}}")
    tokens: Set[str] = set()
    for page in pages:
        for tok in pattern.findall(page):
            tokens.add(tok)
            tokens.add(tok.lower())
            if include_ascii:
                # Inclui versões sem acento para cobrir senhas digitadas em ASCII puro
                ascii_tok = strip_accents(tok)
                tokens.add(ascii_tok)
                tokens.add(ascii_tok.lower())
    return sorted(tokens)


def save_wordlist(words: Iterable[str], output_path: Path) -> int:
    """Remove espaços/duplicatas, ordena os termos e salva o .txt em UTF-8."""
    unique = sorted({w.strip() for w in words if w and w.strip()})
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(unique) + "\n", encoding="utf-8")
    return len(unique)


def iter_wordlist_batches(
    wordlist_paths: Sequence[Path],
    batch_size: int = 250_000,
    mutate: bool = False,
) -> Iterator[List[bytes]]:
    """Lê uma ou mais wordlists em streaming e gera lotes deduplicados em bytes."""
    seen: Set[bytes] = set()
    batch: List[bytes] = []

    def push(cand: str) -> None:
        raw = cand.encode("utf-8", errors="ignore")
        if raw and raw not in seen:
            seen.add(raw)
            batch.append(raw)

    for wl_path in wordlist_paths:
        with wl_path.open("r", encoding="utf-8", errors="ignore") as handle:
            for line in handle:
                word = line.rstrip("\r\n")
                if not word:
                    continue
                if mutate:
                    # Gera variações de caixa, versão sem acento e sufixos comuns
                    variants = {
                        word,
                        word.lower(),
                        word.capitalize(),
                        word.upper(),
                        strip_accents(word.lower()),
                    }
                    for v in variants:
                        for suf in COMMON_SUFFIXES:
                            push(v + suf)
                            if len(batch) >= batch_size:
                                yield batch
                                batch = []
                else:
                    push(word)
                    if len(batch) >= batch_size:
                        yield batch
                        batch = []

    if batch:
        yield batch
