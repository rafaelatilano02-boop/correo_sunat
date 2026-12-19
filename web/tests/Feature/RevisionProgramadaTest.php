<?php

namespace Tests\Feature;

use App\Jobs\RevisarSunat;
use App\Models\User;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\DB;
use Tests\TestCase;

class RevisionProgramadaTest extends TestCase
{
    use RefreshDatabase;

    public function test_desactivada_por_defecto(): void
    {
        $this->artisan('signum:revisar')->assertExitCode(1);
        $this->assertDatabaseCount('jobs', 0);
    }

    public function test_lotes_sin_duplicados_y_pausa_por_error(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $dir = sys_get_temp_dir().'/signum-'.bin2hex(random_bytes(8));
        mkdir($dir);
        $file = $dir.'/signum.sqlite';
        touch($file);
        try {
            // Solo cambia el nombre declarado. Los datos permanecen en memoria y no se inicia Python.
            $this->app->useDatabasePath($dir);
            DB::connection()->setDatabaseName($file);
            $this->app['env'] = 'production';
            config(['signum.sunat'=>true,'signum.automatico'=>true,'signum.admin'=>$admin->id,
                'cache.default'=>'database','queue.connections.database.retry_after'=>1000]);
            foreach (range(1,5) as $id) {
                DB::table('clientes')->insert(['id'=>$id,'nombre'=>'Prueba','ruc'=>sprintf('%011d',$id),
                    'usuario_sol'=>'usuario-ficticio','clave_sol_enc'=>$id === 5 ? null : 'valor-ficticio',
                    'archivado_at'=>$id === 4 ? now() : null]);
            }
            $revision = ['cliente_id'=>2,'user_id'=>$admin->id,'fecha'=>now(),'nuevas'=>0];
            DB::table('revisiones')->insert($revision + ['estado'=>'error']);
            DB::table('revisiones')->insert(['cliente_id'=>3,'estado'=>'parcial'] + $revision);
            $this->assertSame([1,3], RevisarSunat::candidatos()->orderBy('id')->pluck('id')->all());
            $this->artisan('signum:revisar')->assertSuccessful();
            $this->artisan('signum:revisar')->assertSuccessful();
            $this->assertDatabaseCount('jobs', 2);
            foreach (DB::table('jobs')->get() as $job) {
                $this->assertSame('sunat', $job->queue);
                $this->assertStringNotContainsString('ficticio', $job->payload);
            }
            DB::table('revisiones')->insert($revision + ['estado'=>'ok']);
            $this->artisan('signum:revisar')->assertSuccessful();
            $this->assertDatabaseCount('jobs', 3);
            $job = new class(1) extends RevisarSunat {
                public int $llamadas = 0;

                protected function ejecutar(int $admin): int
                {
                    $this->llamadas++;
                    return 9;
                }
            };
            DB::table('clientes')->where('id', 1)->update(['archivado_at'=>now()]);
            $job->handle();
            $this->assertSame(0, $job->llamadas);
            DB::table('clientes')->where('id', 1)->update(['archivado_at'=>null]);
            $job->handle();
            $job->handle();
            $this->assertSame(1, $job->llamadas);
            $this->assertDatabaseHas('revisiones', ['cliente_id'=>1,'estado'=>'error','motivo'=>'worker_9']);
            config(['queue.connections.database.retry_after'=>90]);
            $this->artisan('signum:revisar')->assertExitCode(1);
            config(['queue.connections.database.retry_after'=>1000]);
            DB::table('users')->update(['admin'=>false]);
            $this->artisan('signum:revisar')->assertExitCode(1);
        } finally {
            unlink($file);
            rmdir($dir);
        }
    }
}
