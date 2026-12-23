<?php

namespace App\Jobs;

use App\Http\Controllers\SunatController;
use Illuminate\Contracts\Queue\ShouldBeUnique;
use Illuminate\Contracts\Queue\ShouldQueue;
use Illuminate\Database\Query\Builder;
use Illuminate\Foundation\Queue\Queueable;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;
use Carbon\Carbon;

class RevisarSunat implements ShouldQueue, ShouldBeUnique
{
    use Queueable;

    public int $tries = 1;
    public int $timeout = 930;
    public bool $failOnTimeout = true;

    public function __construct(public int $cliente)
    {
        $this->onConnection('database')->onQueue('sunat');
    }

    public function uniqueId(): string
    {
        return (string) $this->cliente;
    }

    public static function habilitado(): bool
    {
        return config('signum.automatico') && SunatController::habilitado()
            && config('queue.connections.database.retry_after') > 930
            && config('cache.default') === 'database'
            && DB::table('users')->where('admin', true)->where('id', config('signum.admin'))->exists();
    }

    public static function candidatos(): Builder
    {
        $query = DB::table('clientes')->whereNull('archivado_at')
            ->where('usuario_sol', '<>', '')->where('clave_sol_enc', '<>', '');
        $diaria = DB::table('programacion_diaria')->where('id', 1)->first();
        if ($diaria) {
            $ahora = now('America/Lima');
            $turno = $ahora->copy()->setTimeFromTimeString($diaria->hora);
            if ($ahora->lt($turno)) {
                $turno->subDay();
            }
            $desde = $turno->utc();
            if ($desde->lte(Carbon::parse($diaria->updated_at, 'UTC'))) {
                $query->whereRaw('1 = 0');
            } else {
                $query->whereNotExists(function (Builder $r) use ($desde) {
                    $r->selectRaw('1')->from('revisiones')->where('entidad', 'SUNAT')->whereColumn('cliente_id', 'clientes.id')
                        ->where('fecha', '>', $desde->format('Y-m-d H:i:s'));
                });
            }
        } else {
            $query->where(function (Builder $query) {
                foreach ([15,30,60] as $minutos) {
                    $query->orWhere(function (Builder $q) use ($minutos) {
                        $q->where('intervalo_minutos', $minutos)->whereNotExists(function (Builder $r) use ($minutos) {
                            $r->selectRaw('1')->from('revisiones')->where('entidad', 'SUNAT')->whereColumn('cliente_id','clientes.id')
                                ->where('fecha','>',now('UTC')->subMinutes($minutos));
                        });
                    });
                }
            });
        }
        return $query->whereRaw("COALESCE((SELECT estado FROM revisiones WHERE cliente_id = clientes.id AND entidad = 'SUNAT'
                ORDER BY id DESC LIMIT 1), 'nuevo') <> 'error'");
    }

    protected function ejecutar(int $admin): int
    {
        return SunatController::ejecutar($this->cliente, $admin, automatica: true);
    }

    public function handle(): void
    {
        if (!self::habilitado() || !self::candidatos()->where('id', $this->cliente)->exists()) {
            return;
        }
        $admin = config('signum.admin');
        $code = $this->ejecutar($admin);
        if ($code === 0 || $code === 3) {
            return; // Completado o bloqueado por otra revisión del mismo RUC.
        }
        Log::warning('Revisión automática SUNAT incompleta', ['cliente_id'=>$this->cliente, 'codigo'=>$code]);
        // El worker ya guarda los resultados parciales y los errores del portal.
        if ($code !== 4) {
            DB::table('revisiones')->insert(['cliente_id'=>$this->cliente, 'user_id'=>$admin,
                'fecha'=>now('UTC'), 'estado'=>'error', 'motivo'=>'worker_'.$code, 'nuevas'=>0, 'origen'=>'automatica']);
        }
    }
}
