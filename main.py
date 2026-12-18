import argparse
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from filelock import FileLock, Timeout
from playwright.sync_api import TimeoutError as BrowserTimeout
from src.config import ROOT, URLS, number, flag, login_url
from src.database import db
from src.security.crypto import cipher
from src.scraper.base_provider import Options, PortalError
from src.scraper.providers.sunat_buzon import Sunat
from src.scraper.providers.sunafil_casilla import Sunafil
from src.utils.logger import setup, event

PROVIDERS = {"sunat": Sunat, "sunafil": Sunafil}

def run(e: str, ruc: str, dry: bool, *, assisted: bool = False) -> bool:
    info = dict(entidad=e, ruc=ruc, dry_run=dry)
    if not re.fullmatch("[0-9]{11}", ruc):
        event(entidad=e, estado="ruc_invalido")
        return False
    try:
        with FileLock(ROOT / f"storage/locks/{e}_{ruc}.lock", timeout=0):
            user = db.account(e, ruc)
            if not user:
                return True
            start = datetime.now(timezone(timedelta(hours=-5))).replace(tzinfo=None)
            known = db.known(e, ruc)
            old = set(known)
            opts = Options(dry, known, assisted=assisted)
            reason = None
            try:
                PROVIDERS[e]().fetch_notifications(user, opts)
            except PortalError as exc:
                reason = str(exc)
            except BrowserTimeout:
                reason = "timeout"
            except Exception:
                reason = "error_navegador"
            state = ("parcial" if opts.rows else "error") if reason else "ok"
            keys = {(item["tipo_bandeja"], item["code"]) for item in opts.rows}
            new = len(keys - old)
            if not dry:
                new = db.finish(e, ruc, start, state, reason, opts.rows, warnings=opts.warnings)
            event(**info, estado=state, mensaje=reason, encontradas=len(opts.rows),
                  nuevas=new, avisos=opts.warnings, pdfs=sum("path" in item for item in opts.rows),
                  notificaciones=sum(b == "notificaciones" for b, _ in keys),
                  mensajes=sum(b == "mensajes" for b, _ in keys))
            return not reason
    except Timeout:
        event(**info, estado="omitido_por_lock")
    except Exception as exc:
        event(**info, estado="error_local", tipo=type(exc).__name__)
    return False

def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true")
    group.add_argument("--ruc")
    group.add_argument("--init-db", action="store_true")
    parser.add_argument("--entidad", choices=[*URLS, "all"], default="all")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.ruc is not None and not re.fullmatch("[0-9]{11}", args.ruc):
        parser.error("RUC de 11 dígitos")
    if args.limit is not None and args.limit < 1:
        parser.error("Límite positivo requerido")
    if args.init_db and args.dry_run:
        parser.error("Inicialización incompatible con dry-run")
    os.umask(0o077)
    setup()
    try:
        if args.init_db:
            db.init()
            event(estado="esquema_listo")
            return 0
        cipher()
        flag("HEADLESS", True)
        flag("DEBUG_CAPTURE", False)
        number("TIMEOUT_MS", 30000)
        entities = list(URLS) if args.entidad == "all" else [args.entidad]
        if "sunat" in entities:
            flag("SUNAT_ALLOW_AUTO_PREVIEW", True)
        for entity in entities:
            login_url(entity)
        rucs = db.targets(entities, args.ruc, args.limit)
        if not rucs:
            event(estado="sin_contribuyentes")
            return int(args.ruc is not None)
        (ROOT / "storage/locks").mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(max_workers=number("MAX_WORKERS", 1)) as pool:
            jobs = [pool.submit(run, e, r, args.dry_run) for r in rucs for e in entities]
            return int(not all(job.result() for job in jobs))
    except Exception as exc:
        event(estado="error_inicio", tipo=type(exc).__name__)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
