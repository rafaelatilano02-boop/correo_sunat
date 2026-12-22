<?php

namespace Tests\Feature;

use App\Models\User;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;
use Tests\TestCase;

class AdministracionTest extends TestCase
{
    use RefreshDatabase;

    public function test_edita_y_elimina_acceso_sin_perder_lecturas(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $trabajador = User::factory()->create();
        $this->actingAs($admin)->post('/clientes', ['ruc'=>'00000000099','trabajador'=>$trabajador->id]);
        $id = DB::table('clientes')->value('id');
        $documento = DB::table('documentos')->insertGetId(['cliente_id'=>$id,'codigo'=>'1','asunto'=>'Correo ficticio','fecha'=>'2026-01-01','bandeja'=>'mensajes']);
        $this->actingAs($trabajador)->get('/documentos/'.$documento)->assertOk();
        $this->delete('/trabajadores/'.$trabajador->id)->assertForbidden();
        $this->actingAs($admin)->get('/configuracion')->assertOk()->assertSee('Editar credenciales');
        $this->patch('/trabajadores/'.$trabajador->id.'/credenciales', [
            'name'=>'Equipo','email'=>'otro@example.test','password'=>'clave-de-prueba','password_confirmation'=>'clave-de-prueba',
        ])->assertRedirect('/configuracion');
        $this->assertTrue(Hash::check('clave-de-prueba', $trabajador->fresh()->password));
        $this->actingAs($trabajador->fresh())->get('/clientes')->assertRedirect('/ingresar');
        $this->actingAs($admin)->delete('/trabajadores/'.$trabajador->id)->assertRedirect('/configuracion');
        $this->delete('/trabajadores/'.$admin->id)->assertNotFound();
        $this->patch('/trabajadores/'.$trabajador->id, ['activo'=>1])->assertNotFound();
        $this->get('/configuracion')->assertOk()->assertDontSee('otro@example.test');
        $this->assertDatabaseMissing('asignaciones', ['user_id'=>$trabajador->id]);
        $this->assertDatabaseHas('documentos', ['id'=>$documento,'lector_id'=>$trabajador->id]);
        $this->assertDatabaseHas('documento_lecturas', ['documento_id'=>$documento,'user_id'=>$trabajador->id]);
        $this->assertFalse(Hash::check('clave-de-prueba', $trabajador->fresh()->password));
    }

    public function test_importacion_csv_atomica_y_directorio_con_permisos(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $trabajador = User::factory()->create();
        $cabecera = "\xEF\xBB\xBFruc;razon_social;usuario_sol;clave_sol\r\n";
        $subir = fn ($contenido) => ['archivo'=>UploadedFile::fake()->createWithContent('clientes.csv', $cabecera.$contenido)];
        $this->actingAs($trabajador)->get('/clientes/plantilla')->assertForbidden();
        $this->post('/clientes/importar', $subir("00000000001;Ejemplo;;\n"))->assertForbidden();
        $this->actingAs($admin)->get('/clientes/plantilla')->assertOk()->assertSee('ruc;razon_social;usuario_sol;clave_sol');
        $this->post('/clientes/importar', $subir("00000000001;\"Comercial; Norte\";;\n00000000002;Estudio Sur;;\n"))
            ->assertRedirect('/clientes')->assertSessionHasNoErrors();
        $this->get('/clientes?q=Norte')->assertOk()->assertSee('Comercial; Norte')->assertDontSee('Estudio Sur')->assertSee('Editar');
        $this->post('/clientes/importar', $subir("00000000003;Otro;;\n00000000001;Duplicado;;\n"))->assertSessionHasErrors('archivo');
        $this->assertDatabaseMissing('clientes', ['ruc'=>'00000000003']);
        $this->assertDatabaseCount('cambios_cliente', 2);
        DB::table('asignaciones')->insert(['user_id'=>$trabajador->id,'cliente_id'=>DB::table('clientes')->where('ruc','00000000001')->value('id')]);
        $this->actingAs($trabajador)->get('/clientes')->assertOk()->assertSee('Comercial; Norte')->assertDontSee('Estudio Sur')->assertDontSee('Importar varios clientes');
    }

    public function test_todos_ordena_por_fecha_aunque_el_correo_reciente_este_leido(): void
    {
        $admin = User::factory()->create(['admin'=>true]);
        $this->actingAs($admin)->post('/clientes', ['ruc'=>'00000000099']);
        $id = DB::table('clientes')->value('id');
        DB::table('documentos')->insert([
            ['cliente_id'=>$id,'codigo'=>'a','asunto'=>'Correo antiguo','fecha'=>'2026-01-01','leido_at'=>null,'bandeja'=>'mensajes'],
            ['cliente_id'=>$id,'codigo'=>'b','asunto'=>'Correo reciente','fecha'=>'2026-02-01','leido_at'=>'2026-02-02','bandeja'=>'notificaciones'],
        ]);
        $this->get('/todos')->assertOk()->assertSeeInOrder(['Correo reciente','Correo antiguo']);
        $this->get('/todos?filtro=pendientes')->assertOk()->assertSee('Correo antiguo')->assertDontSee('Correo reciente');
    }
}
