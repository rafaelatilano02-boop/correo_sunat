<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Symfony\Component\Process\Process;

class SunatController extends Controller
{
    public static function visorDisponible(): bool
    {
        if (PHP_OS_FAMILY !== 'Linux' || !config('signum.visor_web')
            || config('database.default') !== 'mariadb' || !self::habilitado()) {
            return false;
        }
        $conexion = @stream_socket_client('unix:///tmp/.X11-unix/X99', $errno, $error, 0.2);
        if ($conexion === false) {
            return false;
        }
        fclose($conexion);
        return true;
    }

    public static function habilitado(): bool
    {
        return config('signum.sunat') && self::entornoCompatible();
    }

    public static function sunafilHabilitado(): bool
    {
        return config('signum.sunafil') && self::entornoCompatible();
    }

    public static function visorSunafilDisponible(): bool
    {
        return PHP_OS_FAMILY === 'Windows' && config('database.default') === 'sqlite' && self::sunafilHabilitado();
    }

    private static function entornoCompatible(): bool
    {
        if (!app()->environment('production')) {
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
        return $this->sincronizarEntidad($request, $id, 'SUNAT');
    }

    public function sincronizarSunafil(Request $request, int $id)
    {
        return $this->sincronizarEntidad($request, $id, 'SUNAFIL');
    }

    private function sincronizarEntidad(Request $request, int $id, string $entidad)
    {
        $sunafil = $entidad === 'SUNAFIL';
        abort_unless($request->user()->admin && ($sunafil ? self::sunafilHabilitado() : self::habilitado()), 403);
        abort_unless(DB::table('clientes')->where('id', $id)->whereNull('archivado_at')
            ->where('usuario_sol','<>','')->where('clave_sol_enc','<>','')
            ->when($sunafil, fn ($q) => $q->where('sunafil_habilitado', true))->exists(), 404);
        set_time_limit(0);
        $visor = $request->boolean('visor');
        $adjuntosSunafil = $sunafil && $request->boolean('adjuntos_sunafil');
        $asistida = !$sunafil && $request->boolean('asistida');
        $directo = !$sunafil && $request->boolean('directo');
        if ($request->header('Accept') === 'application/x-ndjson') {
            $admin = $request->user()->id;
            return response()->stream(function () use ($id, $admin, $asistida, $visor, $directo, $entidad, $adjuntosSunafil) {
                $send = static function (array $event) {
                    echo json_encode($event, JSON_THROW_ON_ERROR)."\n";
                    if (ob_get_level()) {
                        ob_flush();
                    }
                    flush();
                };
                $send(['etapa'=>'iniciando']);
                $code = self::ejecutar($id, $admin, $asistida, null, $send, $visor, $directo, entidad: $entidad,
                    adjuntosSunafil: $adjuntosSunafil);
                $fin = ['codigo'=>$code, 'mensaje'=>self::mensaje($code)];
                if (in_array($code, [0,4], true)) {
                    $revision = DB::table('revisiones')->where('cliente_id',$id)->where('entidad', $entidad)->latest('id')->first();
                    if ($revision) {
                        $fin['estado'] = $revision->estado;
                        $fin['nuevas'] = $revision->nuevas;
                    }
                }
                $send($fin);
            }, 200, ['Content-Type'=>'application/x-ndjson','Cache-Control'=>'no-store','X-Accel-Buffering'=>'no']);
        }
        $code = self::ejecutar($id, $request->user()->id, $asistida, visor: $visor, directo: $directo, entidad: $entidad,
            adjuntosSunafil: $adjuntosSunafil);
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

    public static function ejecutar(int $id, int $admin, bool $asistida = false, ?int $documento = null, ?callable $send = null, bool $visor = false, bool $directo = false, bool $automatica = false, string $entidad = 'SUNAT', bool $adjuntosSunafil = false): int
    {
        if ($visor) {
            $sunafil = $entidad === 'SUNAFIL';
            if ($asistida || $documento !== null || !($sunafil ? self::visorSunafilDisponible() : self::visorDisponible())) {
                return $sunafil ? 13 : 14;
            }
        }
        if ($asistida && PHP_OS_FAMILY !== 'Windows'
            && !(app()->runningInConsole() && getenv('SIGNUM_VISUAL_DIAG') === 'true'
                 && getenv('DISPLAY') === ':99')) {
            return 13;
        }
        $root = dirname(base_path());
        $python = $root.'/.venv/'.(PHP_OS_FAMILY === 'Windows' ? 'Scripts/python.exe' : 'bin/python');
        if (!is_file($python)) {
            return 10;
        }
        $env = self::entornoWorker();
        if ($entidad === 'SUNAFIL' && !$automatica) {
            $env['SIGNUM_SUNAFIL_URL_PRUEBA'] = getenv('SIGNUM_SUNAFIL_URL_PRUEBA', true) ?: '';
        }
        if ($visor && $entidad === 'SUNAT') {
            $env['DISPLAY'] = ':99';
        }
        $process = new Process([$python, '-m', 'web.sunat_local'], $root, $env);
        $db = config('database.default') === 'mariadb'
            ? array_intersect_key(DB::connection()->getConfig(), array_flip(['host','port','database','username','password']))
            : null;
        $process->setInput(json_encode(['id'=>$id, 'admin'=>$admin, 'mariadb'=>$db,
            'sqlite_path'=>$db === null ? realpath(DB::connection()->getDatabaseName()) : null,
            'progreso'=>$send !== null, 'documento'=>$documento, 'assisted'=>$asistida, 'visor'=>$visor, 'directo'=>$directo,
            'automatica'=>$automatica, 'entidad'=>$entidad, 'adjuntos_sunafil'=>$adjuntosSunafil,
            'key'=>base64_encode(self::key())], JSON_THROW_ON_ERROR));
        $process->setTimeout(900);
        $process->disableOutput();
        try {
            $buffer = '';
            return $process->run(!$send ? null : static function ($type, $chunk) use ($send, &$buffer) {
                if ($type !== Process::OUT) {
                    return;
                }
                $lines = explode("\n", $buffer.$chunk);
                $buffer = substr(array_pop($lines), 0, 128);
                foreach ($lines as $line) {
                    if (preg_match('/^avance\|(acceso|notificaciones|mensajes|guardando)\|(\d{1,9})\|(\d{1,9})$/D', trim($line), $m)) {
                        $send(['etapa'=>$m[1],'hechos'=>(int)$m[2],'total'=>(int)$m[3]]);
                    }
                }
            });
        } catch (\Symfony\Component\Process\Exception\ProcessTimedOutException) {
            return 9;
        } catch (\Throwable) {
            return -1;
        }
    }

    private static function mensaje(int $code): string
    {
        return match ($code) {
            15 => 'Ya hay una revisión abierta en el visor. Espera a que termine.',
            14 => 'El visor no está disponible. Confirma que noVNC esté activo y actualiza el panel.',
            13 => 'Con verificación requiere una ventana local de Windows. No está disponible en este servidor.',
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
