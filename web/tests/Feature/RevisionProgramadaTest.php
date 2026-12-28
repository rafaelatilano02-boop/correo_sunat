<?php

namespace Tests\Feature;

use App\Jobs\RevisarSunat;
use App\Models\User;
use Carbon\Carbon;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Tests\TestCase;

class RevisionProgramadaTest extends TestCase
{
    use RefreshDatabase;

    public function test_sunafil_conserva_permisos_listado_y_horario_separados(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $trabajador = User::factory()->create(['admin'=>false]);
        foreach ([1, 2] as $id) {
            DB::table('clientes')->insert(['id'=>$id,'nombre'=>'Cliente '.$id,'ruc'=>sprintf('%011d',$id),
                'usuario_sol'=>'ficticio','clave_sol_enc'=>'ficticia','intervalo_minutos'=>15]);
        }
        DB::table('asignaciones')->insert(['user_id'=>$trabajador->id, 'cliente_id'=>1]);
        $this->actingAs($trabajador)->get('/sunafil?cliente=2')->assertNotFound();
        $this->patch('/sunafil/1', ['habilitado'=>1])->assertForbidden();
        $this->post('/sunafil/1/sincronizar')->assertForbidden();
        $this->actingAs($admin)->get('/clientes/editar?cliente=1')->assertOk()->assertSee('Habilitar SUNAFIL')
            ->assertSee('Usuario SOL · Registrado')->assertSee('Clave SOL · Registrada')
            ->assertDontSee('ficticio')->assertDontSee('ficticia');
        DB::table('clientes')->where('id', 2)->update(['usuario_sol'=>'', 'clave_sol_enc'=>'']);
        $this->get('/clientes/editar?cliente=2')->assertOk()
            ->assertSee('Usuario SOL · Sin registrar')->assertSee('Clave SOL · Sin registrar');
        DB::table('clientes')->where('id', 2)->update(['usuario_sol'=>'ficticio', 'clave_sol_enc'=>'ficticia']);
        $this->patch('/sunafil/1', ['habilitado'=>1])->assertRedirect('/clientes/editar?cliente=1');
        $this->get('/clientes/editar?cliente=1')->assertOk()->assertSee('Deshabilitar SUNAFIL');
        $this->post('/sunafil/1/sincronizar')->assertForbidden();
        $this->assertDatabaseHas('clientes', ['id'=>1,'sunafil_habilitado'=>true]);
        $this->assertDatabaseHas('cambios_cliente', ['cliente_id'=>1,'campos'=>'SUNAFIL habilitado']);
        DB::table('revisiones')->insert(['cliente_id'=>1,'user_id'=>$admin->id,'fecha'=>now('UTC'),
            'estado'=>'error','nuevas'=>0,'entidad'=>'SUNAFIL']);
        $documento = DB::table('documentos')->insertGetId(['cliente_id'=>1,'entidad'=>'SUNAFIL',
            'bandeja'=>'notificaciones','codigo'=>'fiscalizacion:uno','asunto'=>'Aviso laboral ficticio','fecha'=>'2026-12-23']);
        DB::table('documentos')->insert(['cliente_id'=>1,'entidad'=>'SUNAFIL',
            'bandeja'=>'notificaciones','codigo'=>'orientacion:dos','asunto'=>'Orientación ficticia','fecha'=>'2026-12-24']);
        DB::table('documentos')->insert(['cliente_id'=>1,'entidad'=>'SUNAFIL',
            'bandeja'=>'notificaciones','codigo'=>'antiguo','asunto'=>'Registro anterior ficticio','fecha'=>'2026-12-22']);
        $accion = DB::table('documentos')->insertGetId(['cliente_id'=>2,'entidad'=>'SUNAFIL',
            'bandeja'=>'notificaciones','codigo'=>'previas:prueba','asunto'=>'Acción ficticia','fecha_texto'=>'02/02/2026 10:20',
            'sunafil_datos'=>json_encode(['acuse'=>'03/02/2026 17:45'])]);
        $pdf = "%PDF-1.4\n%%EOF";
        $archivo = DB::table('documento_archivos')->insertGetId(['documento_id'=>$accion,'nombre'=>'requerimiento.pdf',
            'sha256'=>hash('sha256', $pdf),'bytes'=>strlen($pdf),'contenido'=>base64_encode($pdf)]);
        $descarga = route('sunafil.archivo', ['id'=>$accion, 'archivo'=>$archivo]);
        $this->get('/sunafil?cliente=2&categoria=previas')->assertOk()
            ->assertSee('<th scope="col">Fecha de depósito</th>', false)
            ->assertSee('<th scope="col">Acuse de recibo</th>', false)
            ->assertSeeInOrder(['Acción ficticia', '02/02/2026 10:20', '03/02/2026 17:45'])
            ->assertSee('Descargar requerimiento.pdf');
        $this->get($descarga)->assertOk()->assertHeader('Content-Type', 'application/pdf')->assertContent($pdf);
        $this->get("/documentos/{$accion}/archivos/{$archivo}")->assertNotFound();
        $this->actingAs($trabajador)->get($descarga)->assertNotFound();
        $this->actingAs($admin);
        $this->assertSame([1, 2], RevisarSunat::candidatos()->orderBy('id')->pluck('id')->all());
        $this->get('/sunafil?cliente=1')->assertOk()->assertSee('Aviso laboral ficticio')->assertSee('Última consulta')
            ->assertSee('class="active" aria-current="page"', false)
            ->assertSee('href="'.route('sunafil', ['cliente'=>2]).'"', false)
            ->assertDontSee('Deshabilitar SUNAFIL')
            ->assertSeeInOrder(['Notificaciones de Fiscalización', 'Notificaciones de Cobranza', 'Acciones Previas',
                'Formalización', 'Seguridad y Salud en el Trabajo', 'Sunafil te Orienta'])
            ->assertSee('Registro anterior ficticio')->assertDontSee('Orientación ficticia');
        $this->get('/sunafil?cliente=1&categoria=orientacion')->assertOk()->assertSee('Orientación ficticia')
            ->assertDontSee('Aviso laboral ficticio');
        $this->get('/sunafil?cliente=1&categoria=cobranza')->assertOk()
            ->assertSee('Sin registros importados en esta categoría.')->assertDontSee('Aviso laboral ficticio');
        $this->get('/sunafil?cliente=1&categoria[]=orientacion')->assertOk()->assertSee('Aviso laboral ficticio');
        $this->get('/?cliente=1')->assertOk()->assertDontSee('Aviso laboral ficticio')
            ->assertSee('href="'.route('sunafil', ['cliente'=>1]).'"', false);
        $this->get('/?cliente=2&bandeja=mensajes')->assertOk()
            ->assertSee('href="'.route('sunafil', ['cliente'=>2]).'"', false);
        $this->get('/todos')->assertOk()->assertDontSee('Aviso laboral ficticio');
        $this->get('/documentos/'.$documento)->assertNotFound();
        $this->post('/leer/'.$documento)->assertNotFound();
    }

    public function test_panel_automatico_conserva_el_resultado_tras_una_revision_manual(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $trabajador = User::factory()->create(['admin'=>false]);
        foreach (range(1, 3) as $id) {
            DB::table('clientes')->insert(['id'=>$id,'nombre'=>'Cliente '.$id,'ruc'=>sprintf('%011d', $id),
                'archivado_at'=>$id === 3 ? now() : null]);
        }
        $base = ['user_id'=>$admin->id, 'fecha'=>'2026-12-24 08:15:00', 'estado'=>'ok', 'nuevas'=>0];
        DB::table('revisiones')->insert(['cliente_id'=>1, 'origen'=>'automatica', 'nuevas'=>2] + $base);
        DB::table('revisiones')->insert(['cliente_id'=>1, 'origen'=>'manual', 'nuevas'=>10] + $base);
        DB::table('revisiones')->insert(['cliente_id'=>2] + $base);
        $this->actingAs($trabajador)->get('/automatizacion')->assertForbidden();
        $this->actingAs($admin)->get('/automatizacion')->assertOk()->assertSee('24/12/2026 03:15')
            ->assertSee('2 nuevos')->assertSee('Sin ejecución automática registrada')
            ->assertDontSee('10 nuevos')->assertDontSee('Cliente 3');
    }

    public function test_buzon_sigue_disponible_si_falta_la_migracion_diaria(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $this->actingAs($admin)->post('/clientes', ['ruc'=>'00000000088'])->assertRedirect();
        Schema::drop('programacion_diaria');
        try {
            $this->get('/?cliente=1')->assertOk();
            $this->get('/configuracion')->assertOk()->assertSee('Cierra y vuelve a iniciar Signum Web');
            $this->post('/configuracion/horario', ['activo'=>1, 'hora'=>'23:00'])->assertStatus(503);
        } finally {
            Schema::create('programacion_diaria', function ($t) {
                $t->unsignedTinyInteger('id')->primary();
                $t->string('hora', 5);
                $t->dateTime('updated_at');
            });
        }
    }

    public function test_horario_diario_global_en_hora_peru(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $trabajador = User::factory()->create(['admin'=>false]);
        $this->travelTo(Carbon::parse('2026-12-20 15:00:00', 'UTC'));
        foreach ([1,2,3] as $id) {
            DB::table('clientes')->insert(['id'=>$id, 'nombre'=>'Prueba', 'ruc'=>sprintf('%011d', $id),
                'usuario_sol'=>'ficticio', 'clave_sol_enc'=>'ficticia',
                'intervalo_minutos'=>$id === 1 ? 0 : 15,
                'archivado_at'=>$id === 3 ? now('UTC') : null]);
        }
        $this->actingAs($trabajador)->post('/configuracion/horario', ['activo'=>1, 'hora'=>'23:00'])->assertForbidden();
        $this->actingAs($admin)->post('/configuracion/horario', ['activo'=>1, 'hora'=>'25:00'])
            ->assertSessionHasErrors('hora');
        $this->post('/configuracion/horario', ['activo'=>1, 'hora'=>'23:00'])->assertRedirect();
        $this->get('/configuracion')->assertSee('23:00');
        $this->assertFalse(RevisarSunat::candidatos()->exists());
        $this->travelTo(Carbon::parse('2026-12-21 04:00:00', 'UTC')); // 23:00 en Perú.
        $this->assertSame([1,2], RevisarSunat::candidatos()->orderBy('id')->pluck('id')->all());
        DB::table('revisiones')->insert(['cliente_id'=>1, 'user_id'=>$admin->id,
            'fecha'=>now('UTC')->addMinute(), 'estado'=>'ok', 'nuevas'=>0]);
        $this->travelTo(Carbon::parse('2026-12-21 05:00:00', 'UTC')); // El trabajo puede cruzar medianoche.
        $this->assertSame([2], RevisarSunat::candidatos()->orderBy('id')->pluck('id')->all());
        $this->post('/configuracion/horario', ['hora'=>'23:00'])->assertRedirect();
        $this->assertSame([2], RevisarSunat::candidatos()->orderBy('id')->pluck('id')->all());
    }

    public function test_frecuencia_y_edicion_manual(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $this->actingAs($admin)->post('/clientes',['ruc'=>'00000000099'])->assertRedirect();
        DB::table('clientes')->update(['usuario_sol'=>'demo','clave_sol_enc'=>'demo']);
        $this->assertFalse(RevisarSunat::candidatos()->exists());
        $datos = ['nombre'=>'Prueba'];
        $this->patch('/clientes/1',$datos+['intervalo_minutos'=>5])->assertSessionHasErrors('intervalo_minutos');
        $this->patch('/clientes/1',$datos+['intervalo_minutos'=>60])->assertRedirect();
        $this->get('/clientes/editar?cliente=1')->assertSee('Cada hora');
        $this->assertTrue(RevisarSunat::candidatos()->exists());
        DB::table('revisiones')->insert(['cliente_id'=>1,'user_id'=>$admin->id,'fecha'=>now('UTC'),'estado'=>'ok','nuevas'=>0]);
        $this->travel(30)->minutes();
        $this->assertFalse(RevisarSunat::candidatos()->exists());
        $this->travel(30)->minutes();
        $this->assertTrue(RevisarSunat::candidatos()->exists());
        $this->patch('/clientes/1',$datos+['intervalo_minutos'=>0])->assertRedirect();
        $this->assertFalse(RevisarSunat::candidatos()->exists());
    }

    public function test_horario_sunafil_es_independiente_del_horario_sunat(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $trabajador = User::factory()->create(['admin'=>false]);
        $this->travelTo(Carbon::parse('2026-12-20 15:00:00', 'UTC'));
        foreach (range(1, 5) as $id) {
            DB::table('clientes')->insert(['id'=>$id, 'nombre'=>'Cliente '.$id, 'ruc'=>sprintf('%011d', $id),
                'usuario_sol'=>'ficticio', 'clave_sol_enc'=>$id === 5 ? null : 'ficticia',
                'sunafil_habilitado'=>$id !== 2, 'archivado_at'=>$id === 4 ? now('UTC') : null]);
        }
        $url = '/configuracion/horario/SUNAFIL';
        $this->actingAs($trabajador)->post($url, ['activo'=>1, 'hora'=>'17:30'])->assertForbidden();
        $this->actingAs($admin)->post($url, ['activo'=>1, 'hora'=>'25:30'])->assertSessionHasErrorsIn('sunafil', 'hora');
        $this->post('/configuracion/horario', ['activo'=>1, 'hora'=>'23:00'])->assertRedirect();
        $this->post($url, ['activo'=>1, 'hora'=>'17:30'])->assertRedirect();
        $this->get('/configuracion')->assertOk()->assertSee('17:30')->assertSee('23:00');
        $this->assertFalse(RevisarSunat::candidatos('SUNAFIL')->exists());
        $this->travelTo(Carbon::parse('2026-12-20 22:30:00', 'UTC'));
        $this->assertSame([1, 3], RevisarSunat::candidatos('SUNAFIL')->orderBy('id')->pluck('id')->all());
        $this->assertFalse(RevisarSunat::candidatos()->exists());

        $revision = ['cliente_id'=>1, 'user_id'=>$admin->id, 'fecha'=>now('UTC'), 'estado'=>'ok',
            'nuevas'=>7, 'origen'=>'automatica'];
        DB::table('revisiones')->insert($revision + ['entidad'=>'SUNAT']);
        $this->assertSame([1, 3], RevisarSunat::candidatos('SUNAFIL')->orderBy('id')->pluck('id')->all());
        DB::table('revisiones')->insert(['nuevas'=>3] + $revision + ['entidad'=>'SUNAFIL']);
        $this->assertSame([3], RevisarSunat::candidatos('SUNAFIL')->pluck('id')->all());
        $this->get('/automatizacion?entidad=SUNAFIL')->assertOk()->assertSee('17:30')
            ->assertSee('3 nuevos')->assertDontSee('7 nuevos')->assertSee('SUNAFIL deshabilitado');
        $this->get('/sunafil?cliente=1')->assertOk()->assertSee('Automática');
        $this->post($url, ['hora'=>'17:30'])->assertRedirect();
        $this->assertFalse(RevisarSunat::candidatos('SUNAFIL')->exists());
        $this->assertDatabaseHas('programacion_diaria', ['id'=>1, 'hora'=>'23:00']);
    }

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
            config(['signum.sunat'=>true,'signum.sunafil'=>true,'signum.automatico'=>true,'signum.admin'=>$admin->id,
                'cache.default'=>'database','queue.connections.database.retry_after'=>1000]);
            foreach (range(1,5) as $id) {
                DB::table('clientes')->insert(['id'=>$id,'nombre'=>'Prueba','ruc'=>sprintf('%011d',$id),
                    'usuario_sol'=>'usuario-ficticio','clave_sol_enc'=>$id === 5 ? null : 'valor-ficticio',
                    'intervalo_minutos'=>15,'archivado_at'=>$id === 4 ? now() : null]);
            }
            $revision = ['cliente_id'=>2,'user_id'=>$admin->id,'fecha'=>now('UTC')->subHour(),'nuevas'=>0];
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
            $this->assertDatabaseHas('revisiones', ['cliente_id'=>1,'estado'=>'error','motivo'=>'worker_9','origen'=>'automatica']);
            config(['queue.connections.database.retry_after'=>90]);
            $this->artisan('signum:revisar')->assertExitCode(1);
            config(['queue.connections.database.retry_after'=>1000]);
            DB::table('programacion_diaria')->insert(['id'=>2, 'hora'=>'17:30', 'updated_at'=>now('UTC')]);
            $this->travelTo(Carbon::parse('tomorrow 17:30', 'America/Lima'));
            DB::table('clientes')->where('id', 1)->update(['sunafil_habilitado'=>true]);
            config(['signum.sunat'=>false]);
            $this->artisan('signum:revisar')->assertSuccessful();
            $this->artisan('signum:revisar')->assertSuccessful();
            $this->assertDatabaseCount('jobs', 4);
            $sunafil = unserialize(json_decode(DB::table('jobs')->latest('id')->value('payload'), true)['data']['command']);
            $this->assertSame('SUNAFIL', $sunafil->entidad);
            $this->assertSame(1, $sunafil->cliente);
            $jobSunafil = new class(1, 'SUNAFIL') extends RevisarSunat {
                protected function ejecutar(int $admin): int
                {
                    return 10;
                }
            };
            DB::table('clientes')->where('id', 1)->update(['sunafil_habilitado'=>false]);
            $jobSunafil->handle();
            $this->assertDatabaseMissing('revisiones', ['entidad'=>'SUNAFIL']);
            DB::table('clientes')->where('id', 1)->update(['sunafil_habilitado'=>true]);
            $jobSunafil->handle();
            $this->assertDatabaseHas('revisiones', ['cliente_id'=>1,'entidad'=>'SUNAFIL','motivo'=>'worker_10','origen'=>'automatica']);
            DB::table('users')->update(['admin'=>false]);
            $this->artisan('signum:revisar')->assertExitCode(1);
        } finally {
            unlink($file);
            rmdir($dir);
        }
    }
}
