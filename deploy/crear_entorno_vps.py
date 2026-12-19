"""Crea una sola vez las claves privadas de la instalación nueva en Contabo."""

import base64
import os
from pathlib import Path
import secrets


DESTINO = Path('/root/signum-sol.env')


def main() -> None:
    contenido = '\n'.join([
        'SIGNUM_APP_KEY=base64:' + base64.b64encode(secrets.token_bytes(32)).decode('ascii'),
        'SIGNUM_DB_PASSWORD=' + secrets.token_hex(32),
        'SIGNUM_ROOT_PASSWORD=' + secrets.token_hex(32),
        'SIGNUM_VPS_SYNC=false',
        'SIGNUM_VPS_ADMIN_ID=0',
        '',
    ])
    descriptor = os.open(DESTINO, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, 'w', encoding='ascii') as archivo:
            archivo.write(contenido)
    except BaseException:
        DESTINO.unlink(missing_ok=True)
        raise
    print(f'Entorno creado en {DESTINO} (modo 0600). No se mostraron las claves.')


if __name__ == '__main__':
    main()
