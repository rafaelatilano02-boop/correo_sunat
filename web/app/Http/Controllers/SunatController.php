<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Symfony\Component\Process\Process;

class SunatController extends Controller
{
    public static function habilitado(): bool
    {
        if (!config('signum.sunat') || !app()->environment('production')) {
            return false;
        }
        if (config('database.default') === 'mariadb') {
            $db = DB::connection()->getConfig();
            return config('signum.mariadb') && empty($db['unix_socket']) && empty($db['prefix'])
                && is_string($db['host']) && $db['collation'] === 'utf8mb4_bin';
        }
        return config('database.default') === 'sqlite'
            && realpath(DB::connection()->getDatabaseName()) === realpath(database_path('signum.sqlite'))
            && is_file(database_path('signum.sqlite'));
    }

    private static function key(): string
    {
        return hash_hkdf('sha256', app('encrypter')->getKey(), 32, 'signum-web-sol-v1');
    }

    public static function cifrar(string $clave, string $ruc): string
    {
        $nonce = random_bytes(12);
        $cipher = openssl_encrypt($clave, 'aes-256-gcm', self::key(), OPENSSL_RAW_DATA, $nonce, $tag, $ruc);
        abort_if($cipher === false, 500);
        return 'v1:'.base64_encode($nonce.$cipher.$tag);
    }

    public static function entornoWorker(): array
    {
        // En PHP -S, Symfony puede omitir SystemRoot. Winsock falla al importar asyncio.
        $env = [];
        if (PHP_OS_FAMILY === 'Windows') {
            foreach (['SystemRoot', 'WINDIR', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA',
                      'TEMP', 'TMP', 'PATH', 'COMSPEC', 'PLAYWRIGHT_BROWSERS_PATH'] as $name) {
                $value = getenv($name, true);
                if ($value !== false && $value !== '') {
                    $env[$name] = $value;
                }
            }
        }
        return $env;
    }

    public function sincronizar(Request $request, int $id)
    {
        abort_unless($request->user()->admin && self::habilitado(), 403);
        abort_unless(DB::table('clientes')->where('id', $id)->whereNull('archivado_at')->whereNotNull('clave_sol_enc')->exists(), 404);
        set_time_limit(0);
        $code = self::ejecutar($id, $request->user()->id, $request->boolean('asistida'));
        return back()->with($code === 0 ? 'estado' : 'aviso', self::mensaje($code));
    }

    public function importar(Request $request, int $id)
    {
        abort_unless($request->user()->admin && self::habilitado(), 403);
        $doc = DB::table('documentos')->where('entidad', 'SUNAT')->find($id);
        abort_unless($doc && DB::table('clientes')->whereNull('archivado_at')->whereNotNull('clave_sol_enc')
            ->where('id', $doc->cliente_id)->exists(), 404);
        set_time_limit(0);
        $code = self::ejecutar($doc->cliente_id, $request->user()->id, $request->boolean('asistida'), $id);
        return redirect('/documentos/'.$id)->with($code === 0 ? 'estado' : 'aviso', match ($code) {
            0 => 'Contenido importado.',
            11 => 'No se pudo confirmar el detalle en SUNAT. Se conservó el contenido anterior.',
            12 => 'Importación parcial. No se recuperaron todos los adjuntos.',
            default => self::mensaje($code),
        });
    }

    public static function ejecutar(int $id, int $admin, bool $asistida = false, ?int $documento = null): int
    {
        $root = dirname(base_path());
        $python = $root.'/.venv/'.(PHP_OS_FAMILY === 'Windows' ? 'Scripts/python.exe' : 'bin/python');
        if (!is_file($python)) {
            return 10;
        }
        $process = new Process([$python, '-m', 'web.sunat_local'], $root, self::entornoWorker());
        $db = config('database.default') === 'mariadb'
            ? array_intersect_key(DB::connection()->getConfig(), array_flip(['host','port','database','username','password']))
            : null;
        $process->setInput(json_encode(['id'=>$id, 'admin'=>$admin, 'mariadb'=>$db,
            'documento'=>$documento, 'assisted'=>$asistida, 'key'=>base64_encode(self::key())], JSON_THROW_ON_ERROR));
        $process->setTimeout(900);
        $process->disableOutput();
        try {
            return $process->run();
        } catch (\Symfony\Component\Process\Exception\ProcessTimedOutException) {
            return 9;
        } catch (\Throwable) {
            return -1;
        }
    }

    private static function mensaje(int $code): string
    {
        return match ($code) {
            9 => 'La revisión superó los 15 minutos y fue interrumpida.',
            10 => 'No se encontró Python en el entorno .venv del proyecto.',
            0 => 'Revisión finalizada.',
            1 => 'Python no pudo iniciar el módulo de sincronización.',
            2 => 'El worker no pudo preparar la revisión. Verifica que la cuenta siga activa.',
            3 => 'Ya hay una revisión en curso para este cliente.',
            4 => 'Revisión incompleta. Consulta el estado de la última revisión.',
            5 => 'No se pudo acceder a la base local del buzón.',
            6 => 'No se pudo guardar la revisión en la base local.',
            7 => 'Windows no pudo iniciar los servicios de red del worker (10106).',
            8 => 'Faltan dependencias de Python para el worker.',
            default => 'No se pudo ejecutar el proceso de sincronización.',
        };
    }
}
