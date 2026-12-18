import json
from datetime import datetime
import logging
from logging.handlers import RotatingFileHandler
from src.config import ROOT

log = logging.getLogger("bot")

def setup() -> None:
    path = ROOT / "logs/bot.log"
    path.parent.mkdir(exist_ok=True)
    log.setLevel(logging.INFO)
    log.addHandler(logging.StreamHandler())
    log.addHandler(RotatingFileHandler(path, maxBytes=5000000, backupCount=5, encoding="utf8"))

def event(**fields: object) -> None:
    log.info(json.dumps({"timestamp": datetime.now().astimezone().isoformat(), **fields}))
