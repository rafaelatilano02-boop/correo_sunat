"""Prueba optativa con Docker, MariaDB temporal y datos ficticios. Sin tráfico a SUNAT."""
import base64
import hashlib
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from web import sunat_local as worker
from web.detalle import guardar_detalle
from src.security.crypto import encrypt, decrypt
from src.scraper.providers.sunat_buzon import Sunat


WEB = Path(__file__).resolve().parents[1]


def run(*cmd, env=None, data=None):
    return subprocess.run(cmd, cwd=WEB, env=env, input=data, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=120, check=True).stdout


class Ensayo(unittest.TestCase):
    @patch.dict(os.environ, {})
    def test_migracion(self):
        self.assertFalse((WEB/'bootstrap/cache/config.php').exists())
        version = os.getenv('TEST_MARIA_VERSION', '10.6')
        self.assertIn(version, ('10.5','10.6'))
        password = secrets.token_hex(24)
        env = dict(os.environ, MARIADB_ROOT_PASSWORD=secrets.token_hex(24), MARIADB_DATABASE='ensayo',
                   MARIADB_USER='prueba', MARIADB_PASSWORD=password)
        cid = run('docker','run','--rm','-d','--tmpfs','/var/lib/mysql','-p','127.0.0.1::3306',
                  '-e','MARIADB_ROOT_PASSWORD','-e','MARIADB_DATABASE','-e','MARIADB_USER',
                  '-e','MARIADB_PASSWORD','mariadb:'+version,env=env).decode().strip().splitlines()[-1]
        self.assertRegex(cid, r'^[a-f0-9]{64}$')
        self.addCleanup(run,'docker','stop',cid)
        port = run('docker','port',cid,'3306/tcp').decode().strip().split(':')[-1]
        db = dict(host='127.0.0.1',port=port,database='ensayo',username='prueba',password=password)
        for i in range(60):
            try:
                with worker.conexion(db):
                    break
            except worker.pymysql.MySQLError:
                time.sleep(1)
        else:
            self.fail('No arrancó MariaDB')
        app_key = secrets.token_bytes(32)
        key = base64.b64encode(HKDF(algorithm=hashes.SHA256(),length=32,salt=None,
                                   info=b'signum-web-sol-v1').derive(app_key)).decode()
        os.environ['MASTER_KEY'] = key
        env = dict(os.environ, APP_ENV='testing',APP_DEBUG='false',DB_URL='',DB_CONNECTION='mariadb',
                   DB_HOST=db['host'], DB_PORT=port, DB_USERNAME='prueba',DB_PASSWORD=password,
                   DB_DATABASE='ensayo',DB_COLLATION='utf8mb4_bin',DB_SOCKET='',SIGNUM_VPS_SYNC='false',
                   APP_KEY='base64:'+base64.b64encode(app_key).decode())
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/'copia.sqlite'
            source.touch()
            sqlite_env = dict(env,DB_CONNECTION='sqlite',DB_DATABASE=str(source))
            for config in (sqlite_env,env):
                run('php','artisan','migrate','--force',env=config)
            con = sqlite3.connect(source)
            with con:
                con.execute("INSERT INTO users(id,name,email,password,admin) VALUES(1,'A','a@test.invalid','-',1)")
                for i in range(1,101):
                    ruc = f'{i:011d}'
                    con.execute("INSERT INTO clientes(id,ruc,nombre,usuario_sol,clave_sol_enc) VALUES(?,?,'Prueba','demo',?)",
                                (i,ruc,encrypt('ficticia',ruc)))
                con.execute('INSERT INTO asignaciones VALUES(1,1)')
            row = dict(tipo_bandeja='mensajes',code='A',subject='Aviso á',date=None,raw=None,
                       attached=True,status='leido',etiquetas={'COBRANZA':'#ffee00'})
            worker.guardar(con,1,1,[row],None)
            pdf = b'%PDF-1.4\n%%EOF'
            file = ('aviso.pdf',hashlib.sha256(pdf).hexdigest(),len(pdf),base64.b64encode(pdf).decode())
            guardar_detalle(con,False,1,1,('mensajes','A'),('Detalle',[file],False))
            with con:
                con.execute('UPDATE documentos SET lector_id=1, leido_at=CURRENT_TIMESTAMP, notificado_usuario=1')
            con.close()
            cmd = ('php','artisan','signum:importar-sqlite',str(source))
            with self.assertRaises(subprocess.CalledProcessError):
                run(*cmd,'--aplicar',env=dict(env,APP_KEY='base64:'+base64.b64encode(secrets.token_bytes(32)).decode()))
            run(*cmd,env=env)
            run(*cmd,'--aplicar',env=env)
            with self.assertRaises(subprocess.CalledProcessError):
                run(*cmd,'--aplicar',env=env)

            def simular(user, opts):
                self.assertEqual(decrypt(user['clave_sol_enc'],user['ruc']), 'ficticia')
                for item in [dict(row),dict(row,code='a'),dict(row,tipo_bandeja='notificaciones')]:
                    opts.rows.append(item)
                    opts.on_row(None,None,item)

            with patch.object(worker,'ROOT',Path(tmp)), patch.object(Sunat,'fetch_notifications',side_effect=simular), \
                 patch('web.detalle.extraer',return_value=('Prueba',[file],False)) as extraer:
                inicio = time.monotonic()
                for i in [*range(1,101),1]:
                    self.assertEqual(worker.ejecutar(dict(key=key,id=i,admin=1,assisted=False,mariadb=db)),0)
                print('101 revisiones simuladas en segundos',round(time.monotonic()-inicio,2))
                self.assertEqual(extraer.call_count,299)

            with worker.conexion(db) as dest, dest.cursor() as cur:
                cur.execute('SELECT cuerpo FROM documento_detalles WHERE documento_id=1')
                self.assertEqual(cur.fetchone()[0],'Detalle')
                guardar_detalle(dest,True,1,1,('mensajes','A'),('Detalle actualizado',[file],False))
                cur.execute('SELECT contenido FROM documento_archivos WHERE documento_id=1')
                self.assertEqual(cur.fetchall(),((file[3],),))
            shell = ('docker','exec','-i',cid,'sh','-ec')
            auth = 'export MYSQL_PWD="$MARIADB_ROOT_PASSWORD"; '
            dump = run(*shell,auth+'mariadb-dump --single-transaction --skip-comments ensayo')
            run(*shell,auth+'mariadb -e "CREATE DATABASE restaurada"; mariadb restaurada',data=dump)
            restored = run(*shell,auth+'mariadb-dump --single-transaction --skip-comments restaurada')
            self.assertEqual(hashlib.sha256(dump).digest(),hashlib.sha256(restored).digest())
            with worker.conexion(db) as dest, dest.cursor() as cur:
                for table, count in [('clientes',100),('documentos',300),('documento_etiquetas',300),
                                     ('documento_archivos',300),('documento_detalles',300),('revisiones',102)]:
                    cur.execute('SELECT count(*) FROM '+table)
                    self.assertEqual(cur.fetchone()[0],count)
                cur.execute('SELECT count(lector_id),sum(notificado_usuario),count(leido_at) FROM documentos')
                self.assertEqual(cur.fetchone(),(1,1,1))
                cur.execute('SELECT nuevas FROM revisiones ORDER BY id DESC LIMIT 1')
                self.assertEqual(cur.fetchone()[0],0)


if __name__ == '__main__':
    unittest.main()
