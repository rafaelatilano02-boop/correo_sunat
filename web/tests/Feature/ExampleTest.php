<?php

namespace Tests\Feature;

use App\Models\User;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\DB;
use Tests\TestCase;

class ExampleTest extends TestCase
{
    use RefreshDatabase;

    public function test_abrir_correo_registra_primera_lectura_sin_afectar_otras_vistas(): void
    {
        $this->artisan('signum:demo')->expectsQuestion('Elige una contraseña local para la demo (mínimo 12 caracteres)', 'clave-ficticia')->assertSuccessful();
        $equipo = User::where('admin', false)->first();
        $admin = User::where('admin', true)->first();
        $this->actingAs($equipo)->get('/panel')->assertOk()->assertHeader('Cache-Control', 'no-store, private');
        $this->get('/todos')->assertOk()->assertHeader('Cache-Control', 'no-store, private');
        $this->get('/?cliente=1')->assertOk()->assertHeader('Cache-Control', 'no-store, private')
            ->assertSee('Aviso de vencimiento');
        $this->assertDatabaseHas('documentos', ['id'=>1, 'leido_at'=>null]);
        $this->get('/documentos/1')->assertOk()->assertSee('Leído por el equipo')
            ->assertSee('primera lectura:')->assertSee('Usuarios que abrieron este correo');
        $primera = DB::table('documentos')->find(1);
        $this->assertSame($equipo->id, $primera->lector_id);
        $this->assertNotNull($primera->leido_at);
        $this->assertDatabaseHas('documento_lecturas', ['documento_id'=>1, 'user_id'=>$equipo->id]);
        $this->get('/?cliente=1&q=Aviso%20de%20vencimiento')->assertOk()
            ->assertDontSee('class="unread"', false)->assertSee('Leído por '.$equipo->name);
        $this->get('/?cliente=1&filtro=pendientes')->assertDontSee('Aviso de vencimiento');
        $this->get('/documentos/1')->assertOk();
        $this->assertSame(1, DB::table('documento_lecturas')->where('documento_id', 1)->count());
        $this->travel(5)->minutes();
        $this->actingAs($admin)->get('/documentos/1')->assertOk()->assertSee($equipo->name)->assertSee($admin->name);
        $this->assertEquals($primera, DB::table('documentos')->find(1));
        $this->assertSame(2, DB::table('documento_lecturas')->where('documento_id', 1)->count());
        $this->actingAs($equipo)->get('/documentos/6')->assertNotFound();
        $this->assertDatabaseHas('documentos', ['id'=>6, 'leido_at'=>null]);
        $this->assertSame(0, DB::table('documento_lecturas')->where('documento_id', 6)->count());
    }

    public function test_lectura_masiva_solo_en_la_bandeja_autorizada(): void
    {
        $this->artisan('signum:demo')->expectsQuestion('Elige una contraseña local para la demo (mínimo 12 caracteres)', 'clave-ficticia')->assertSuccessful();
        $worker = User::where('admin', false)->first();
        $this->actingAs($worker)->post('/leer/1');
        $original = DB::table('documentos')->find(1);
        $this->get('/')->assertSee('Marcar todos como leídos');
        $datos = ['bandeja'=>'notificaciones', 'hasta'=>3];
        $this->post('/clientes/2/leer-todos', $datos)->assertNotFound();
        $this->post('/clientes/1/leer-todos', ['bandeja'=>'otra'])->assertSessionHasErrors('bandeja');
        $this->post('/clientes/1/leer-todos', $datos)->assertRedirect();
        $this->assertSame(0, DB::table('documentos')->where('cliente_id',1)->where('bandeja','notificaciones')->whereNull('leido_at')->count());
        $this->assertDatabaseHas('documentos', ['cliente_id'=>1, 'bandeja'=>'mensajes', 'leido_at'=>null]);
        $this->assertDatabaseHas('documentos', ['cliente_id'=>2, 'leido_at'=>null]);
        $this->actingAs(User::where('admin',true)->first())->post('/clientes/1/leer-todos', $datos);
        $this->assertEquals($original, DB::table('documentos')->find(1));
    }

    public function test_etiquetas_por_bandeja_y_cliente(): void
    {
        $this->artisan('signum:demo')->expectsQuestion('Elige una contraseña local para la demo (mínimo 12 caracteres)', 'clave-ficticia')->assertSuccessful();
        $this->actingAs(User::where('admin', false)->first());
        $this->get('/')->assertSee('Todas las etiquetas')->assertDontSee('id="tag-filter"',false);
        foreach ([1=>'COBRANZA',6=>'OTRO CLIENTE'] as $id=>$nombre) {
            DB::table('documento_etiquetas')->insert(['documento_id'=>$id,'nombre'=>$nombre,'color'=>'#ffcc00']);
        }
        $this->get('/?etiqueta=COBRANZA&filtro=pendientes')->assertOk()
            ->assertSee('--fondo:#ffcc00;--texto:#000',false)->assertSee('aria-current="true" >COBRANZA',false)
            ->assertSee('Aviso de vencimiento')->assertSee('#ffcc00')
            ->assertSee('1–1 de 1')->assertDontSee('OTRO CLIENTE');
        $this->get('/?bandeja=mensajes')->assertDontSee('COBRANZA');
        $this->get('/?etiqueta=COBRANZA&q=sinresultado')->assertSee('Sin coincidencias');
    }

    public function test_edicion_y_revocacion_de_acceso(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $a = User::factory()->create(['admin'=>false]);
        $b = User::factory()->create(['admin'=>false]);
        $this->actingAs($admin)->post('/clientes', ['ruc'=>'00000000099','trabajador'=>$a->id])->assertRedirect();
        $this->get('/clientes/editar?cliente=1')->assertOk()->assertSee('Guardar cambios');
        $datos = ['nombre'=>'Ejemplo','equipo'=>[$b->id]];
        $this->actingAs($a)->get('/clientes/editar?cliente=1')->assertForbidden();
        $this->patch('/clientes/1', $datos)->assertForbidden();
        $this->actingAs($admin)->patch('/clientes/1', $datos + ['ruc'=>'00000000098'])->assertSessionHasErrors('ruc');
        $this->patch('/clientes/1', ['nombre'=>'Ejemplo','equipo'=>[$admin->id]])->assertSessionHasErrors('equipo.0');
        $this->patch('/clientes/1', $datos)->assertRedirect();
        $this->get('/clientes/editar?cliente=1')->assertSee('Razón social, Asignaciones');
        $this->assertDatabaseCount('cambios_cliente', 2);
        $this->actingAs($a)->get('/?cliente=1')->assertNotFound();
        $this->actingAs($b)->get('/?cliente=1')->assertOk()->assertSee('Ejemplo');
        $this->actingAs($admin)->patch('/clientes/1', ['nombre'=>'Ejemplo','retirar'=>'1'])->assertRedirect();
        $this->actingAs($b)->get('/?cliente=1')->assertNotFound();
    }

    public function test_configuracion_local_de_sunat(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $this->actingAs($admin)->post('/clientes/1/sincronizar')->assertForbidden();
        $dir = sys_get_temp_dir().'/signum-'.bin2hex(random_bytes(8));
        mkdir($dir);
        $file = $dir.'/signum.sqlite';
        touch($file);
        try {
            // Solo se cambia la ruta declarada. La conexión de prueba sigue en memoria.
            $this->app->useDatabasePath($dir);
            DB::connection()->setDatabaseName($file);
            $this->app['env'] = 'production';
            config(['signum.sunat'=>true]);
            $this->get('/clientes/nuevo')->assertSee('Clave SOL');
            $ruc = '00000000099';
            $this->post('/clientes', ['_token'=>session()->token(),'ruc'=>$ruc,'usuario'=>'demo','password'=>'ficticia'])->assertRedirect();
            $token = DB::table('clientes')->value('clave_sol_enc');
            $this->assertStringStartsWith('v1:', $token);
            $raw = base64_decode(substr($token,3));
            $key = hash_hkdf('sha256', app('encrypter')->getKey(), 32, 'signum-web-sol-v1');
            $this->assertSame('ficticia', openssl_decrypt(substr($raw,12,-16),'aes-256-gcm',$key,
                OPENSSL_RAW_DATA,substr($raw,0,12),substr($raw,-16),$ruc));
            $this->get('/')->assertSee('Sincronizar')->assertSee('Con verificación')->assertDontSee($token);
            $this->get('/')->assertDontSee('Sincronizar con visor');
            $revision = ['cliente_id'=>1,'user_id'=>$admin->id,'fecha'=>'2026-12-24 08:15:00','estado'=>'ok','nuevas'=>0];
            DB::table('revisiones')->insert($revision);
            $this->get('/?cliente=1')->assertSee('Origen no registrado');
            DB::table('revisiones')->insert($revision + ['origen'=>'automatica']);
            $this->get('/?cliente=1')->assertSee('<strong>Automática</strong>', false);
            DB::table('revisiones')->insert($revision + ['origen'=>'manual']);
            $this->get('/?cliente=1')->assertSee('<strong>Manual</strong>', false);
            $this->post('/clientes/1/sincronizar', ['_token'=>session()->token(), 'visor'=>1])
                ->assertRedirect()->assertSessionHas('aviso', 'El visor no está disponible. Confirma que noVNC esté activo y actualiza el panel.');
            $form = ['_token'=>session()->token(),'nombre'=>'Ejemplo'];
            $this->patch('/clientes/1', $form)->assertRedirect();
            $this->assertSame($token, DB::table('clientes')->value('clave_sol_enc'));
            $this->patch('/clientes/1', $form + ['usuario'=>'otro'])->assertSessionHasErrors('password');
            $this->patch('/clientes/1', $form + ['usuario'=>'otro','password'=>'solo-prueba'])->assertRedirect();
            $nuevo = DB::table('clientes')->value('clave_sol_enc');
            $this->assertNotSame($token, $nuevo);
            $this->assertStringStartsWith('v1:', $nuevo);
            $this->get('/clientes/editar?cliente=1')->assertSee('Credenciales SOL')->assertDontSee('solo-prueba')->assertDontSee($nuevo);
            $csv = \Illuminate\Http\UploadedFile::fake()->createWithContent('clientes.csv',
                "ruc;razon_social;usuario_sol;clave_sol\n00000000098;Cliente importado;demo;\"clave;de prueba\"\n");
            $this->post('/clientes/importar', ['_token'=>session()->token(),'archivo'=>$csv])->assertRedirect('/clientes')->assertSessionHasNoErrors();
            $guardado = DB::table('clientes')->where('ruc', '00000000098')->value('clave_sol_enc');
            $this->assertStringStartsWith('v1:', $guardado);
            $bytes = base64_decode(substr($guardado, 3));
            $this->assertSame('clave;de prueba', openssl_decrypt(substr($bytes,12,-16),'aes-256-gcm',$key,
                OPENSSL_RAW_DATA,substr($bytes,0,12),substr($bytes,-16),'00000000098'));
            $this->get('/clientes')->assertSee('Cliente importado')->assertDontSee($guardado)->assertDontSee('clave;de prueba');
        } finally {
            unlink($file);
            rmdir($dir);
        }
    }

    public function test_detalle_privado_y_archivos(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $equipo = User::factory()->create();
        $otro = User::factory()->create();
        $this->actingAs($admin)->post('/clientes', ['ruc'=>'00000000099','trabajador'=>$equipo->id])->assertRedirect();
        foreach ([1,2] as $id) {
            DB::table('documentos')->insert(['cliente_id'=>1,'bandeja'=>'notificaciones','codigo'=>'m'.$id,'asunto'=>'Prueba']);
        }
        $pdf = "%PDF-1.4\n%%EOF";
        DB::table('documento_detalles')->insert(['documento_id'=>1,'cuerpo'=>"Primer\t párrafo\n\n \t\n\u{a0}\n\n<script>prueba()</script>",
            'importado_at'=>now(),'incompleto'=>false]);
        DB::table('documento_archivos')->insert(['documento_id'=>1,'nombre'=>'aviso.pdf',
            'sha256'=>hash('sha256',$pdf),'bytes'=>strlen($pdf),'contenido'=>base64_encode($pdf)]);
        $url = '/documentos/1/archivos/1';
        $this->actingAs($equipo)->get('/')->assertSee('/documentos/1');
        $this->get('/documentos/1')->assertOk()->assertSee('&lt;script&gt;',false)->assertSee('Ver PDF')->assertSee('Adjunto del correo')
            ->assertSee("<p>Primer párrafo</p>\n<p>&lt;script&gt;",false);
        DB::table('documento_archivos')->where('id',1)->update(['origen'=>'enlace']);
        $this->get('/documentos/1')->assertSee('Enlace del mensaje')->assertSee('Descargar aviso.pdf');
        $antes = "Resolución\n\nPulse aquí o ";
        DB::table('documento_detalles')->where('documento_id',1)->update([
            'cuerpo'=>$antes.'aquí para leer.',
            'enlaces'=>json_encode([[strlen($antes),strlen('aquí'),hash('sha256',$pdf)]])
        ]);
        $this->get('/documentos/1')->assertOk()
            ->assertSee('Pulse aquí o <a class="mail-download" href="'.$url.'" download',false)
            ->assertSee('>aquí</a> para leer.',false)->assertDontSee('Descargar aviso.pdf');
        $this->get($url)->assertDownload('aviso.pdf')->assertContent($pdf);
        $this->get($url.'?ver=1')->assertHeader('Content-Type','application/pdf');
        $this->get('/documentos/2/archivos/1')->assertNotFound();
        $this->assertDatabaseHas('documentos',['id'=>1,'lector_id'=>$equipo->id]);
        $this->post('/documentos/1/importar')->assertForbidden();
        $this->actingAs($otro)->get($url)->assertNotFound();
        $this->get('/documentos/1')->assertNotFound();
        $this->actingAs($admin)->delete('/clientes/1')->assertRedirect();
        $this->get($url)->assertNotFound();
    }

    public function test_equipo_y_auditoria(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $datos = ['name'=>'Equipo','email'=>'turno@example.test','password'=>'prueba-local-123',
            'password_confirmation'=>'prueba-local-123','admin'=>true];
        $this->actingAs($admin)->post('/trabajadores', $datos)->assertRedirect('/configuracion');
        $t = User::where('email', $datos['email'])->firstOrFail();
        $this->assertFalse((bool)$t->admin);
        $this->post('/trabajadores', $datos)->assertSessionHasErrors('email');
        $this->patch('/trabajadores/'.$admin->id, ['activo'=>0])->assertNotFound();
        $this->post('/clientes', ['ruc'=>'00000000099','trabajador'=>$t->id])->assertRedirect();
        $this->delete('/clientes/1')->assertRedirect();
        $this->post('/clientes/1/restaurar')->assertRedirect();
        $this->get('/configuracion')->assertSeeInOrder(['Cliente restaurado','Cliente archivado','Cliente registrado']);
        $this->assertSame(3, DB::table('cambios_cliente')->where('user_id',$admin->id)->count());
        $url = '/trabajadores/'.$t->id;
        $this->actingAs($t)->post('/trabajadores', $datos)->assertForbidden();
        $this->patch($url, ['activo'=>0])->assertForbidden();
        $this->actingAs($admin)->patch($url, ['activo'=>0])->assertRedirect();
        $this->patch('/clientes/1', ['nombre'=>'Ejemplo','equipo'=>[$t->id]])->assertSessionHasErrors('equipo.0');
        $this->actingAs($t->fresh())->get('/')->assertRedirect('/ingresar');
        $this->post('/ingresar', $datos)->assertSessionHasErrors('email');
        $this->actingAs($admin)->patch($url, ['activo'=>1])->assertRedirect();
        $this->actingAs($t->fresh())->withSession(['version_acceso'=>0])->get('/')->assertRedirect('/ingresar');
        $this->post('/ingresar', $datos)->assertRedirect('/');
        $this->get('/?cliente=1')->assertOk();
    }

    public function test_archivo_reversible_conserva_documentos_y_restringe_acceso(): void
    {
        $this->artisan('signum:demo')->expectsQuestion('Elige una contraseña local para la demo (mínimo 12 caracteres)', 'clave-ficticia')->assertSuccessful();
        $admin = User::where('admin', true)->first();
        $equipo = User::where('admin', false)->first();
        $this->actingAs($equipo)->get('/')->assertDontSee('Eliminar cliente');
        $this->delete('/clientes/1')->assertForbidden();
        $this->get('/configuracion')->assertForbidden();
        $this->post('/leer/1');
        $doc = DB::table('documentos')->find(1);
        $this->actingAs($admin)->get('/')->assertSee('Eliminar cliente');
        $this->delete('/clientes/1')->assertRedirect('/configuracion');
        $this->get('/configuracion')->assertSee('Comercial Andina')->assertSee('Restaurar');
        $this->get('/')->assertDontSee('Comercial Andina');
        $this->actingAs($equipo)->get('/?cliente=1')->assertNotFound();
        $this->post('/leer/2')->assertNotFound();
        $this->post('/clientes/1/restaurar')->assertForbidden();
        $this->actingAs($admin)->post('/clientes/1/restaurar')->assertRedirect();
        $this->actingAs($equipo)->get('/')->assertSee('Comercial Andina');
        $this->assertEquals($doc, DB::table('documentos')->find(1));
    }

    public function test_alta_de_cliente_y_asignacion(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $equipo = User::factory()->create();
        $datos = ['ruc'=>'00000000099','nombre'=>'Cliente ficticio','trabajador'=>$equipo->id];
        $this->actingAs($equipo)->get('/')->assertDontSee('Registrar cliente');
        $this->get('/clientes/nuevo')->assertForbidden();
        $this->post('/clientes', $datos)->assertForbidden();
        $this->actingAs($admin)->get('/')->assertSee('Registrar cliente');
        $this->get('/clientes/nuevo')->assertOk()->assertSee('Guardar cliente');
        $this->post('/clientes', ['ruc'=>'123'])->assertSessionHasErrors('ruc');
        $this->post('/clientes', $datos)->assertRedirect('/?cliente=1');
        $this->get('/?cliente=1')->assertSee('Cliente ficticio')->assertSee('Sin registros importados');
        $this->post('/clientes', $datos)->assertSessionHasErrors('ruc');
        $this->post('/clientes', ['ruc'=>'00000000098'])->assertRedirect();
        $this->actingAs($equipo)->get('/')->assertSee('Cliente ficticio')->assertDontSee('00000000098');
    }

    public function test_lectura_compartida_y_asignaciones(): void
    {
        $this->get('/')->assertRedirect('/ingresar');
        $this->get('/ingresar')->assertOk();
        $this->artisan('signum:demo')->expectsQuestion('Elige una contraseña local para la demo (mínimo 12 caracteres)', 'clave-ficticia')->assertSuccessful();
        $this->post('/ingresar', ['email'=>'equipo@signum.test', 'password'=>'clave-ficticia'])->assertRedirect('/');
        $this->get('/')->assertOk()->assertSee('Comercial Andina')->assertDontSee('Grupo Pacífico');
        $this->get('/?cliente=2')->assertNotFound();
        $this->post('/leer/6')->assertNotFound();
        $this->post('/leer/1')->assertRedirect();
        $first = DB::table('documentos')->find(1);
        $this->assertSame(auth()->id(), $first->lector_id);
        $this->travel(5)->minutes();
        $this->actingAs(User::where('admin', true)->first())->post('/leer/1')->assertRedirect();
        $this->get('/')->assertOk()->assertSee('Grupo Pacífico')->assertSee('Leído por Equipo')->assertSee('2 sin leer');
        $this->assertEquals($first, DB::table('documentos')->find(1));
        $this->get('/?filtro=pendientes')->assertDontSee('Aviso de vencimiento');
        $this->get('/?bandeja=mensajes')->assertSee('Comunicación informativa');
        $this->post('/salir')->assertRedirect('/ingresar');
    }
}
