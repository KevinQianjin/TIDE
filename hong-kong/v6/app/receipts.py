"""Detached Ed25519 signatures using OpenSSL 3, provided with CPython.
The judge has a distinct keypair. No judge private key enters the public host.
"""

from pathlib import Path
from functools import lru_cache
import ctypes as ct
import json
import hashlib
import re
import os

P = ct.c_void_p
N = ct.c_size_t
INT = ct.c_int
STRING = ct.c_char_p
LIB = Path(__file__).resolve().parents[1] / "runtime/python/libcrypto-3.dll"


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def digest(data):
    if isinstance(data, str):
        data = data.encode("utf8")
    return hashlib.sha256(data).hexdigest()


def hexd(value, length=64):
    if not isinstance(value, str) or len(value) != length or re.fullmatch("[0-9a-f]+", value) is None:
        raise ValueError("Invalid receipt field")
    return value


def require(condition, msg="Receipt mismatch"):
    if not condition:
        raise ValueError(msg)


@lru_cache(None)
def openssl():
    lib = ct.CDLL(str(LIB))
    for name, restype, args in [
        ("EVP_PKEY_new_raw_public_key_ex", P, [P, STRING, STRING, P, N]),
        ("EVP_PKEY_new_raw_private_key_ex", P, [P, STRING, STRING, P, N]),
        ("EVP_PKEY_get_raw_public_key", INT, [P, P, ct.POINTER(N)]),
        ("EVP_PKEY_free", None, [P]),
        ("EVP_MD_CTX_new", P, []),
        ("EVP_MD_CTX_free", None, [P]),
        ("EVP_DigestVerifyInit", INT, [P, P, P, P, P]),
        ("EVP_DigestVerify", INT, [P, P, N, P, N]),
        ("EVP_DigestSignInit", INT, [P, P, P, P, P]),
        ("EVP_DigestSign", INT, [P, P, ct.POINTER(N), P, N]),
    ]:
        f = getattr(lib, name)
        f.argtypes = args
        f.restype = restype
    return lib


def verify(public, body, signature):
    lib = openssl()
    key = bytes.fromhex(hexd(public))
    sig = bytes.fromhex(hexd(signature, 128))
    data = body.encode("utf8")
    k = lib.EVP_PKEY_new_raw_public_key_ex(None, b"ED25519", None, key, 32)
    ctx = lib.EVP_MD_CTX_new()
    try:
        require(k and ctx and lib.EVP_DigestVerifyInit(ctx, None, None, None, k) == 1)
        require(lib.EVP_DigestVerify(ctx, sig, len(sig), data, len(data)) == 1, "Invalid signature")
    finally:
        lib.EVP_MD_CTX_free(ctx)
        lib.EVP_PKEY_free(k)


class Signer:
    def __init__(self):
        lib = openssl()
        seed = os.urandom(32)
        self.key = lib.EVP_PKEY_new_raw_private_key_ex(None, b"ED25519", None, seed, len(seed))
        buf = ct.create_string_buffer(32)
        size = N(32)
        require(
            self.key
            and lib.EVP_PKEY_get_raw_public_key(self.key, buf, ct.byref(size)) == 1
            and size.value == 32
        )
        self.public = buf.raw.hex()

    def sign(self, body):
        data = body.encode("utf8")
        lib = openssl()
        ctx = lib.EVP_MD_CTX_new()
        try:
            require(self.key and ctx and lib.EVP_DigestSignInit(ctx, None, None, None, self.key) == 1)
            out = ct.create_string_buffer(64)
            size = N(64)
            require(lib.EVP_DigestSign(ctx, out, ct.byref(size), data, len(data)) == 1 and size.value == 64)
            return out.raw.hex()
        finally:
            lib.EVP_MD_CTX_free(ctx)

    def close(self):
        if self.key:
            openssl().EVP_PKEY_free(self.key)
            self.key = None


def statement(room, action, head, bodyhash):
    return "TIDE4|" + hexd(room, 32) + "|" + action + "|" + hexd(head) + "|" + hexd(bodyhash)
