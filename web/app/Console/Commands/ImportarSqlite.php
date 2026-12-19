<?php

namespace App\Console\Commands;

use Illuminate\Console\Command;
use Illuminate\Support\Facades\DB;
use RuntimeException;
use Throwable;

class ImportarSqlite extends Command
{
    protected $signature = 'signum:importar-sqlite {copia} {--aplicar}';
    protected $description = 'Verifica una copia SQLite en MariaDB vacía. Sin --aplicar revierte la transacción.';

    public function handle(): int
    {
        $ruta = realpath($this->argument('copia'));
        if (!$ruta || !is_file($ruta) || $ruta === realpath(database_path('signum.sqlite'))
            || config('database.default') !== 'mariadb' || config('signum.automatico')
            || DB::connection()->getConfig('collation') !== 'utf8mb4_bin') {
            $this->error('Se requiere una copia separada, MariaDB utf8mb4_bin y automatización desactivada.');
            return 1;
        }
        config(['database.connections.origen'=>['driver'=>'sqlite','database'=>$ruta,'prefix'=>'']]);
        $origen = DB::connection('origen');
        $tablas = ['users','clientes','asignaciones','documentos','documento_etiquetas','revisiones','cambios_cliente',
            'documento_detalles','documento_archivos'];
        $tabla = 'origen';
        try {
            $origen->statement('PRAGMA query_only = ON');
            $origen->beginTransaction();
            if ($origen->selectOne('PRAGMA integrity_check')->integrity_check !== 'ok'
                || $origen->select('PRAGMA foreign_key_check') || $origen->table('jobs')->exists()) {
                throw new RuntimeException();
            }
            DB::beginTransaction();
            foreach (array_merge($tablas, ['jobs','sessions']) as $tabla) {
                if (DB::table($tabla)->exists()) {
                    throw new RuntimeException();
                }
            }
            $key = hash_hkdf('sha256', app('encrypter')->getKey(), 32, 'signum-web-sol-v1');
            foreach ($tablas as $tabla) {
                $n = 0;
                foreach ($origen->table($tabla)->orderBy('rowid')->lazy($tabla === 'documento_archivos' ? 1 : 250) as $fila) {
                    if ($tabla === 'clientes' && $fila->clave_sol_enc !== null) {
                        $raw = base64_decode(substr($fila->clave_sol_enc, 3), true);
                        if (!str_starts_with($fila->clave_sol_enc, 'v1:') || !$raw || strlen($raw) < 29
                            || openssl_decrypt(substr($raw,12,-16), 'aes-256-gcm', $key, OPENSSL_RAW_DATA,
                                substr($raw,0,12), substr($raw,-16), $fila->ruc) === false) {
                            throw new RuntimeException();
                        }
                    }
                    if ($tabla === 'users') {
                        $fila->remember_token = null;
                    }
                    DB::table($tabla)->insert((array)$fila);
                    $n++;
                }
                if (DB::table($tabla)->count() !== $n) {
                    throw new RuntimeException();
                }
                $this->line($tabla.' · '.$n);
            }
            $origen->rollBack();
            if ($this->option('aplicar')) {
                DB::commit();
                $this->info('Importación confirmada.');
            } else {
                DB::rollBack();
                $this->info('Ensayo completado. Filas revertidas.');
            }
            return 0;
        } catch (Throwable) {
            DB::rollBack();
            $origen->rollBack();
            $this->error('Importación cancelada en '.$tabla.'. Verifica destino vacío, esquema, copia y APP_KEY.');
            return 1;
        }
    }
}
