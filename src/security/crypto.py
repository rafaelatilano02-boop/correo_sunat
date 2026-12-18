import os
from base64 import b64encode, b64decode
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from src.config import required

def cipher() -> AESGCM:
    try:
        key = b64decode(required("MASTER_KEY"), validate=True)
        if len(key) == 32:
            return AESGCM(key)
    except ValueError:
        pass
    raise ValueError("MASTER_KEY")

def encrypt(password: str, ruc: str) -> str:
    nonce = os.urandom(12)
    data = cipher().encrypt(nonce, password.encode(), ruc.encode())
    return "v1:" + b64encode(nonce + data).decode()

def decrypt(token: str, ruc: str) -> str:
    if not token.startswith("v1:"):
        raise ValueError("formato")
    raw = b64decode(token[3:], validate=True)
    return cipher().decrypt(raw[:12], raw[12:], ruc.encode()).decode()
