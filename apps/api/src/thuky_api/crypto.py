"""Mã hóa xác thực tại chỗ (Encrypt-then-MAC) cho kho `pii_vault` bằng thư viện chuẩn Python.

Định dạng chuỗi mã hóa: `v1:<salt_b64>:<nonce_b64>:<ciphertext_b64>:<mac_b64>`.
- Dẫn xuất khóa enc_key & mac_key bằng PBKDF2-HMAC-SHA256 (100_000 vòng).
- Sinh keystream CTR bằng HMAC-SHA256(enc_key, nonce || counter).
- Xác thực toàn vẹn bằng HMAC-SHA256 trên toàn bộ header + ciphertext (chống sửa trộm).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct

_VERSION = "v1"
_ITERATIONS = 100_000


def _derive_keys(secret: str, salt: bytes) -> tuple[bytes, bytes]:
    material = hashlib.pbkdf2_hmac(
        "sha256",
        secret.encode("utf-8"),
        salt,
        _ITERATIONS,
        dklen=64,
    )
    return material[:32], material[32:]


def _keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    blocks: list[bytes] = []
    counter = 0
    produced = 0
    while produced < length:
        block = hmac.new(enc_key, nonce + struct.pack(">Q", counter), hashlib.sha256).digest()
        blocks.append(block)
        produced += len(block)
        counter += 1
    return b"".join(blocks)[:length]


def encrypt_vault_payload(plaintext: str, secret: str) -> str:
    """Mã hóa JSON của `PiiVault`; nếu `secret` rỗng thì trả nguyên chuỗi plaintext."""
    if not secret:
        return plaintext
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(16)
    enc_key, mac_key = _derive_keys(secret, salt)
    raw = plaintext.encode("utf-8")
    stream = _keystream(enc_key, nonce, len(raw))
    ct = bytes(a ^ b for a, b in zip(raw, stream, strict=True))
    mac = hmac.new(mac_key, b"v1" + salt + nonce + ct, hashlib.sha256).digest()
    parts = [
        _VERSION,
        base64.urlsafe_b64encode(salt).decode("ascii"),
        base64.urlsafe_b64encode(nonce).decode("ascii"),
        base64.urlsafe_b64encode(ct).decode("ascii"),
        base64.urlsafe_b64encode(mac).decode("ascii"),
    ]
    return ":".join(parts)


def decrypt_vault_payload(stored: str, secret: str) -> str:
    """Giải mã JSON của `PiiVault` và kiểm tra MAC; hỗ trợ đọc dữ liệu plaintext cũ."""
    if not stored.startswith(f"{_VERSION}:"):
        return stored
    if not secret:
        raise ValueError("Kho PII đã được mã hóa nhưng thiếu biến môi trường THUKY_VAULT_SECRET.")
    parts = stored.split(":")
    if len(parts) != 5:
        raise ValueError("Định dạng ciphertext PII Vault không hợp lệ.")
    _, salt_b64, nonce_b64, ct_b64, mac_b64 = parts
    salt = base64.urlsafe_b64decode(salt_b64)
    nonce = base64.urlsafe_b64decode(nonce_b64)
    ct = base64.urlsafe_b64decode(ct_b64)
    expected_mac = base64.urlsafe_b64decode(mac_b64)

    enc_key, mac_key = _derive_keys(secret, salt)
    actual_mac = hmac.new(mac_key, b"v1" + salt + nonce + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(actual_mac, expected_mac):
        raise ValueError("Xác thực toàn vẹn PII Vault thất bại (sai khóa hoặc dữ liệu bị sửa).")

    stream = _keystream(enc_key, nonce, len(ct))
    raw = bytes(a ^ b for a, b in zip(ct, stream, strict=True))
    return raw.decode("utf-8")
