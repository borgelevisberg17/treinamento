"""Motor paralelo acelerado com Numba para verificação de arquivos ZIP (ZipCrypto)."""

from __future__ import annotations

import struct
import time
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

import numpy as np
from numba import njit, prange


def _build_crc_table() -> np.ndarray:
    """Gera a tabela padrão de 256 entradas para o cálculo CRC32 (polinômio 0xEDB88320)."""
    table = np.zeros(256, dtype=np.uint32)
    poly = 0xEDB88320
    for i in range(256):
        crc = i
        for _ in range(8):
            crc = (crc >> 1) ^ poly if (crc & 1) else (crc >> 1)
        table[i] = crc
    return table


CRC_TABLE = _build_crc_table()


@dataclass(frozen=True)
class ZipTargetInfo:
    """Metadados binários da menor entrada criptografada de um arquivo ZIP."""

    path: Path
    entry_name: str
    compress_type: int
    enc_hdr: np.ndarray
    enc_body: np.ndarray
    check_byte: int
    expected_crc: int
    expected_size: int


def parse_zip_target(zip_path: Path) -> ZipTargetInfo:
    """Lê o cabeçalho local e os dados criptografados da menor entrada do arquivo ZIP."""
    raw = zip_path.read_bytes()
    with zipfile.ZipFile(zip_path, "r") as zf:
        encrypted_entries = [info for info in zf.infolist() if info.flag_bits & 0x1]
        if not encrypted_entries:
            raise ValueError(f"O arquivo '{zip_path}' não possui entradas criptografadas.")
        # Escolhe a menor entrada compactada para validar falsos positivos mais rápido
        zinfo = min(encrypted_entries, key=lambda item: item.compress_size)

    # Bit 6 (0x40) ou compress_type 99 indicam AES/criptografia forte (não suportados pelo ZipCrypto)
    if zinfo.flag_bits & 0x40 or zinfo.compress_type == 99:
        raise NotImplementedError(
            f"A entrada '{zinfo.filename}' usa criptografia AES/forte, não suportada pelo motor ZipCrypto."
        )

    off = zinfo.header_offset
    sig, _, flags, comp, mtime, _, crc, csize, _, fnlen, exlen = struct.unpack(
        "<IHHHHHIIIHH", raw[off : off + 30]
    )
    if sig != 0x04034B50:
        raise ValueError(f"Assinatura de cabeçalho local inválida em '{zip_path}'.")

    # Os primeiros 12 bytes após nome/campo extra são o cabeçalho de criptografia do ZipCrypto
    data_start = off + 30 + fnlen + exlen
    enc_hdr = np.frombuffer(raw[data_start : data_start + 12], dtype=np.uint8).copy()
    enc_body = np.frombuffer(raw[data_start + 12 : data_start + csize], dtype=np.uint8).copy()

    # Quando o bit 3 (0x8, data descriptor) está ativo, o check_byte vem do mtime; senão, do CRC
    check_byte = (mtime >> 8) & 0xFF if (flags & 0x8) else (crc >> 24) & 0xFF

    return ZipTargetInfo(
        path=zip_path,
        entry_name=zinfo.filename,
        compress_type=comp,
        enc_hdr=enc_hdr,
        enc_body=enc_body,
        check_byte=check_byte,
        expected_crc=zinfo.CRC,
        expected_size=zinfo.file_size,
    )


@njit(parallel=True, cache=True)
def _check_batch_kernel(
    pw_bytes: np.ndarray,
    offsets: np.ndarray,
    lengths: np.ndarray,
    enc_hdr: np.ndarray,
    enc_body: np.ndarray,
    crctable: np.ndarray,
    check_byte: int,
    is_deflate: int,
) -> np.ndarray:
    """Kernel compilado em paralelo que filtra senhas pelo check_byte e cabeçalho Deflate."""
    n = len(lengths)
    hits = np.zeros(n, dtype=np.uint8)
    for idx in prange(n):
        # Chaves iniciais padrão da especificação PKZIP / ZipCrypto
        k0 = np.uint32(305419896)
        k1 = np.uint32(591751049)
        k2 = np.uint32(878082192)
        start = offsets[idx]
        ln = lengths[idx]

        # Atualiza as 3 chaves com os bytes da senha candidata
        for j in range(ln):
            c = np.uint32(pw_bytes[start + j])
            k0 = (k0 >> np.uint32(8)) ^ crctable[(k0 ^ c) & np.uint32(0xFF)]
            k1 = (k1 + (k0 & np.uint32(0xFF))) * np.uint32(134775813) + np.uint32(1)
            k2 = (k2 >> np.uint32(8)) ^ crctable[(k2 ^ (k1 >> np.uint32(24))) & np.uint32(0xFF)]

        # Descriptografa os 12 bytes do cabeçalho ZipCrypto; o 12º byte deve bater com check_byte
        last_c = np.uint32(0)
        for j in range(12):
            k = k2 | np.uint32(2)
            keybyte = ((k * (k ^ np.uint32(1))) >> np.uint32(8)) & np.uint32(0xFF)
            c = np.uint32(enc_hdr[j]) ^ keybyte
            last_c = c
            k0 = (k0 >> np.uint32(8)) ^ crctable[(k0 ^ c) & np.uint32(0xFF)]
            k1 = (k1 + (k0 & np.uint32(0xFF))) * np.uint32(134775813) + np.uint32(1)
            k2 = (k2 >> np.uint32(8)) ^ crctable[(k2 ^ (k1 >> np.uint32(24))) & np.uint32(0xFF)]

        if last_c == np.uint32(check_byte):
            # Em Deflate, os bits 1-2 (BTYPE) não podem ser 3 (0b11 = reservado/inválido)
            if is_deflate and len(enc_body) > 0:
                k = k2 | np.uint32(2)
                keybyte = ((k * (k ^ np.uint32(1))) >> np.uint32(8)) & np.uint32(0xFF)
                b0 = np.uint32(enc_body[0]) ^ keybyte
                if (b0 & np.uint32(6)) != np.uint32(6):
                    hits[idx] = 1
            else:
                hits[idx] = 1
    return hits


def _verify_full_entry(target: ZipTargetInfo, pwd: bytes) -> bool:
    """Confirma a senha candidata descomprimindo o payload e validando tamanho + CRC32."""
    dec = zipfile._ZipDecrypter(pwd)
    dec(target.enc_hdr.tobytes())
    decrypted = dec(target.enc_body.tobytes())
    try:
        if target.compress_type == 8:
            data = zlib.decompress(decrypted, -15)
        elif target.compress_type == 0:
            data = decrypted
        else:
            with zipfile.ZipFile(target.path, "r") as zf:
                data = zf.read(target.entry_name, pwd=pwd)
    except Exception:
        return False
    return len(data) == target.expected_size and (zlib.crc32(data) & 0xFFFFFFFF) == target.expected_crc


def test_candidate_batch(target: ZipTargetInfo, candidates: List[bytes]) -> Optional[bytes]:
    """Empacota um lote de senhas em arrays NumPy e valida os hits encontrados pelo kernel."""
    if not candidates:
        return None
    buf = b"".join(candidates)
    pw_bytes = np.frombuffer(buf, dtype=np.uint8)
    lengths = np.fromiter((len(c) for c in candidates), dtype=np.int32, count=len(candidates))
    offsets = np.zeros(len(candidates), dtype=np.int64)
    if len(candidates) > 1:
        np.cumsum(lengths[:-1], out=offsets[1:])

    hits = _check_batch_kernel(
        pw_bytes,
        offsets,
        lengths,
        target.enc_hdr,
        target.enc_body,
        CRC_TABLE,
        target.check_byte,
        1 if target.compress_type == 8 else 0,
    )
    for idx in np.nonzero(hits)[0]:
        pw = candidates[idx]
        if _verify_full_entry(target, pw):
            return pw
    return None


def search_archive(
    zip_path: Path,
    candidate_batches: Iterable[List[bytes]],
    output_dir: Optional[Path] = None,
) -> Tuple[Optional[bytes], List[Path]]:
    """Percorre os lotes de senhas até encontrar a correta e extrai o conteúdo se solicitado."""
    target = parse_zip_target(zip_path)
    total = 0
    t0 = time.time()
    for batch in candidate_batches:
        total += len(batch)
        found = test_candidate_batch(target, batch)
        if found is not None:
            dt = time.time() - t0
            print(
                f"[FOUND] {zip_path.name} -> {found.decode('utf-8', errors='replace')!r} "
                f"({total:,} testadas em {dt:.2f}s)"
            )
            extracted: List[Path] = []
            if output_dir is not None:
                dest = output_dir / zip_path.stem
                dest.mkdir(parents=True, exist_ok=True)
                with zipfile.ZipFile(zip_path, "r") as zf:
                    zf.extractall(path=dest, pwd=found)
                    extracted = [dest / name for name in zf.namelist()]
                print(f"[EXTRACTED] {len(extracted)} arquivo(s) salvo(s) em {dest}")
            return found, extracted

    dt = time.time() - t0
    rate = total / max(dt, 1e-6)
    print(f"[DONE] Nenhuma correspondência em {total:,} candidatos ({dt:.2f}s, {rate:,.0f} pw/s).")
    return None, []
