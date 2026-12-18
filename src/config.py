import os
from pathlib import Path
from urllib.parse import urlsplit
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", interpolate=False)
URLS = {
    "sunat": "https://e-menu.sunat.gob.pe/cl-ti-itmenu/MenuInternet.htm",
    "sunafil": "https://casillaelectronica.sunafil.gob.pe/si.inbox/Login/SUNAT",
}

def required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(name)
    return value

def flag(name: str, default: bool) -> bool:
    value = os.getenv(name, str(default)).lower()
    if value not in ("true", "false", "1", "0"):
        raise ValueError(name)
    return value in ("true", "1")

def number(name: str, default: int) -> int:
    try:
        n = int(os.getenv(name, str(default)))
        if n > 0:
            return n
    except ValueError:
        pass
    raise ValueError(name)

def trusted(url: str) -> bool:
    parsed = urlsplit(url)
    return parsed.scheme == "https" and ("." + (parsed.hostname or "")).endswith(
        (".sunat.gob.pe", ".sunafil.gob.pe"))

def login_url(entity: str) -> str:
    name = entity.upper() + "_LOGIN_URL"
    url = os.getenv(name) or URLS[entity]
    if not trusted(url):
        raise ValueError(name)
    return url
