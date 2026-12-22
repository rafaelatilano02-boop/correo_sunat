"""Crea dist/Instalar-SignumSOL.exe con lo que ya hay en esta PC. No descarga nada.

Uso: .venv\\Scripts\\python.exe instalador\\construir.py [--php CARPETA] [--composer composer.phar] [--vendor web\\vendor]
"""
import argparse
import io
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
AQUI = RAIZ / 'instalador'
CSC = Path(os.environ['SystemRoot']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
SYSTEM32 = Path(os.environ['SystemRoot']) / 'System32'
# Lista cerrada: solo archivos versionados bajo estas rutas. Nunca .env, bases, storage ni logs.
CODIGO = ('src/', 'web/app/', 'web/bootstrap/', 'web/config/', 'web/public/', 'web/resources/', 'web/routes/',
          'web/database/migrations/', 'web/database/seeders/', 'web/database/factories/', 'web/artisan',
          'web/composer.json', 'web/composer.lock', 'web/.env.example', 'web/sunat_local.py', 'web/detalle.py')
PHP = ('php.exe', 'php8ts.dll', 'libcrypto-3-x64.dll', 'libssl-3-x64.dll', 'libsqlite3.dll', 'license.txt',
       'ext/php_mbstring.dll', 'ext/php_openssl.dll', 'ext/php_fileinfo.dll', 'ext/php_pdo_sqlite.dll', 'ext/php_sqlite3.dll')
RUNTIME = ('vcruntime140.dll', 'vcruntime140_1.dll', 'msvcp140.dll')
PROHIBIDO = re.compile(r'(^|/)(\.env|auth\.json|[^/]*\.(sqlite[^/]*|log|key|bak))$', re.I)


def copiar(origen, destino, *ignorar):
    shutil.copytree(origen, destino, ignore=shutil.ignore_patterns('__pycache__', *ignorar), dirs_exist_ok=True)


def carpeta_php():
    for base in sorted(Path('C:/laragon/bin/php').glob('php-8.*'), reverse=True):
        m = re.match(r'php-8\.(\d+)', base.name)
        if m and int(m[1]) >= 3 and (base / 'php8ts.dll').exists():
            return base
    sys.exit('No se encontró PHP 8.3 o superior. Indica --php CARPETA.')


def preparar_php(dest, php, composer, vendor):
    # Usar el último commit, no cambios a medio hacer en la carpeta de trabajo.
    tar = subprocess.check_output(['git', 'archive', '--format=tar', 'HEAD', *(c.rstrip('/') for c in CODIGO)], cwd=RAIZ)
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(dest, filter='data')
    for rel in PHP:
        (dest / 'php' / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(php / rel, dest / 'php' / rel)
    shutil.copy2(AQUI / 'php.ini', dest / 'php/php.ini')
    for nombre in RUNTIME:
        shutil.copy2(SYSTEM32 / nombre, dest / 'php' / nombre)

    # Paquetes PHP sin los de desarrollo. Composer solo retira; la red queda deshabilitada.
    copiar(vendor, dest / 'web/vendor')
    subprocess.run([php / 'php.exe', composer, 'install', '--no-dev', '--no-scripts', '--no-interaction', '--quiet',
                    '--optimize-autoloader', f'--working-dir={dest / "web"}'],
                   env=dict(os.environ, COMPOSER_DISABLE_NETWORK='1'), check=True)


def preparar_python(dest):
    base = Path(sys.base_prefix)
    destino = dest / 'python'
    destino.mkdir(parents=True)
    dll = f'python3{sys.version_info.minor}.dll'
    for nombre in ('python.exe', 'python3.dll', dll):
        shutil.copy2(base / nombre, destino / nombre)
    licencia = next(base.glob('LICENSE*'))
    shutil.copy2(licencia, destino / 'LICENSE.txt')
    copiar(base / 'DLLs', destino / 'DLLs', '_tkinter*', 'tcl*', 'tk*', '_test*', '*.ico', '*.cat')
    copiar(base / 'Lib', destino / 'Lib', 'site-packages', 'test', 'idlelib', 'tkinter', 'turtledemo', 'ensurepip')
    (destino / 'version.txt').write_text('.'.join(map(str, sys.version_info[:3])))
    for nombre in RUNTIME:
        shutil.copy2(SYSTEM32 / nombre, destino / nombre)

    # El programa escribe pyvenv.cfg al abrirse, con la carpeta real de la instalación.
    (dest / '.venv/Scripts').mkdir(parents=True)
    shutil.copy2(Path(sys.prefix) / 'Scripts/python.exe', dest / '.venv/Scripts/python.exe')
    copiar(Path(sys.prefix) / 'Lib/site-packages', dest / '.venv/Lib/site-packages', 'pip', 'pip-*')

def archivos_navegador():
    """Chromium se empaqueta directo desde Playwright, sin copia intermedia."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        version = Path(pw.chromium.executable_path).parents[1]
    for carpeta in (version, *version.parent.glob('winldd-*')):
        for f in carpeta.rglob('*'):
            rel = f.relative_to(carpeta.parent).as_posix()
            if f.is_file() and '%' not in rel and f.suffix != '.log':
                yield f, 'navegadores/' + rel


def comprimir(zip_, lote):
    with zipfile.ZipFile(zip_, 'w', zipfile.ZIP_DEFLATED, compresslevel=5) as z:
        for ruta, nombre in lote:
            z.write(ruta, nombre)
    return zip_


def compilar(salida, *fuentes):
    subprocess.run([CSC, '/nologo', '/codepage:65001', '/target:winexe', '/platform:x64', '/optimize+', '/warnaserror+',
                    f'/win32icon:{AQUI / "signum.ico"}', f'/win32manifest:{AQUI / "app.manifest"}',
                    *('/r:' + r for r in ('System.Web.Extensions.dll', 'System.IO.Compression.dll')),
                    f'/out:{salida}', *(AQUI / f for f in fuentes)], check=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--php', type=Path)
    p.add_argument('--composer', type=Path, default=Path('C:/laragon/bin/composer/composer.phar'))
    p.add_argument('--vendor', type=Path, default=RAIZ / 'web/vendor')
    p.add_argument('--salida', type=Path, default=RAIZ / 'dist/Instalar-SignumSOL.exe')
    a = p.parse_args()
    pendientes = subprocess.check_output(['git', 'status', '--porcelain', '--', *(c.rstrip('/') for c in CODIGO), 'instalador'],
                                         cwd=RAIZ, text=True, encoding='utf-8').rstrip()
    if pendientes:
        sys.exit('Hay cambios sin guardar en Git que no entrarían en el instalador. '
                 'Haz git add y git commit, y vuelve a intentar:\n' + pendientes)
    inicio = time.time()
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='signum_') as temp, ThreadPoolExecutor(4) as hilos:
        dest = Path(temp) / 'p'
        dest.mkdir()
        tareas = [hilos.submit(preparar_php, dest, (a.php or carpeta_php()).resolve(), a.composer, a.vendor),
                  hilos.submit(preparar_python, dest)]
        navegador = list(archivos_navegador())
        for t in tareas:
            t.result()
        shutil.copy2(AQUI / 'LEEME.txt', dest / 'LEEME.txt')
        commit = subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], cwd=RAIZ, text=True).strip()
        (dest / 'version.txt').write_text(f'{datetime.now():%Y.%m.%d.%H%M} ({commit})')
        compilar(dest / 'SignumSOL.exe', 'Lanzador.cs', 'Comun.cs')
        compilar(Path(temp) / 'setup.exe', 'Instalador.cs', 'Comun.cs')
        archivos = [(f, f.relative_to(dest).as_posix()) for f in dest.rglob('*') if f.is_file()] + navegador
        nombres = [n for _, n in archivos]
        malos = [n for n in nombres if PROHIBIDO.search(n)]
        if malos:
            sys.exit('Archivos privados en el paquete: ' + ', '.join(malos))
        # Cuatro ZIP de tamaño parecido, comprimidos a la vez.
        lotes = [[0, []] for _ in range(4)]
        for ruta, nombre in sorted(archivos, key=lambda x: -x[0].stat().st_size):
            menor = min(lotes, key=lambda x: x[0])
            menor[0] += ruta.stat().st_size + 20000
            menor[1].append((ruta, nombre))
        zips = list(hilos.map(lambda x: comprimir(Path(temp) / f'{x[0]}.zip', x[1][1]), enumerate(lotes)))
        parcial = a.salida.with_suffix('.parcial')
        with parcial.open('wb') as f:
            f.write((Path(temp) / 'setup.exe').read_bytes())
            for z in zips:
                with z.open('rb') as origen:
                    shutil.copyfileobj(origen, f, 1 << 20)
            f.write(struct.pack('<4q', *(z.stat().st_size for z in zips)) + b'SIGNUMSOL1')
        os.replace(parcial, a.salida)
    print(f'{a.salida} {a.salida.stat().st_size / 1e6:.0f} MB, {len(nombres)} archivos, '
          f'ruta más larga {max(map(len, nombres))}, {time.time() - inicio:.0f} s')


if __name__ == '__main__':
    main()
