<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Symfony\Component\Process\Process;

class SunatController extends Controller
{
    public static function habilitado(): bool
    {
        return config('signum.sunat') && app()->environment('production')
            && config('database.default') === 'sqlite'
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
        $root = dirname(base_path());
        $python = $root.'/.venv/'.(PHP_OS_FAMILY === 'Windows' ? 'Scripts/python.exe' : 'bin/python');
        if (!is_file($python)) {
            return back()->with('aviso', 'No se encontró Python en el entorno .venv del proyecto.');
        }
        $process = new Process([$python, '-m', 'web.sunat_local'], $root, self::entornoWorker());
        $process->setInput(json_encode(['id'=>$id, 'admin'=>$request->user()->id,
            'assisted'=>$request->boolean('asistida'), 'key'=>base64_encode(self::key())], JSON_THROW_ON_ERROR));
        $process->setTimeout(900);
        $process->disableOutput();
        set_time_limit(0);
        try {
            $code = $process->run();
        } catch (\Symfony\Component\Process\Exception\ProcessTimedOutException) {
            return back()->with('aviso', 'La revisión superó los 15 minutos y fue interrumpida.');
        } catch (\Throwable) {
            $code = -1;
        }
        return back()->with($code === 0 ? 'estado' : 'aviso', match ($code) {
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
        });
    }
}
