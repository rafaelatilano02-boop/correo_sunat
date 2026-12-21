<?php

use App\Models\User;
use Illuminate\Support\Facades\Artisan;
use Illuminate\Support\Facades\DB;
use App\Http\Controllers\SunatController;
use Illuminate\Support\Facades\Schedule;
use App\Jobs\RevisarSunat;

Artisan::command('signum:revisar', function () {
    if (!RevisarSunat::habilitado()) {
        $this->error('Revisión automática desactivada o configuración VPS incompleta.');
        return 1;
    }
    foreach (RevisarSunat::candidatos()->select('id')->lazyById() as $cliente) {
        RevisarSunat::dispatch($cliente->id);
    }
    return 0;
});

if (config('signum.automatico')) {
    Schedule::command('signum:revisar')->everyMinute()->withoutOverlapping(15);
}

// El programa instalado en Windows usa --falta y --entrada; la consola pregunta los datos.
Artisan::command('signum:admin {--falta} {--entrada}', function () {
    if ($this->option('falta')) {
        return User::exists() ? 0 : 3;
    }
    if (User::exists()) {
        return 0;
    }
    if ($this->option('entrada')) {
        $datos = json_decode((string) stream_get_contents(STDIN), true);
        $email = is_string($datos['email'] ?? null) ? trim($datos['email']) : '';
        $password = is_string($datos['password'] ?? null) ? $datos['password'] : '';
        $repetida = $password;
    } else {
        $email = trim((string) $this->ask('Correo del administrador'));
        $password = (string) $this->secret('Contraseña (mínimo 12 caracteres)');
        $repetida = (string) $this->secret('Repite la contraseña');
    }
    if (!filter_var($email, FILTER_VALIDATE_EMAIL) || strlen($password) < 12 ||
        !hash_equals($password, $repetida)) {
        $this->error('Revisa el correo, la longitud y la confirmación de la contraseña.');
        return 1;
    }
    $user = new User(['name'=>'Administrador', 'email'=>$email, 'password'=>$password]);
    $user->admin = true;
    $user->save();
    $this->info('Administrador creado.');
});

Artisan::command('signum:ver-acceso {cliente}', function () {
    if (getenv('SIGNUM_VISUAL_DIAG') !== 'true' || getenv('DISPLAY') !== ':99') {
        $this->error('El visor temporal no está activo.');
        return 1;
    }
    $id = (int) $this->argument('cliente');
    $admin = (int) getenv('SIGNUM_VPS_ADMIN_ID');
    if ($id < 1 || $admin < 1 || !DB::table('users')->where('id', $admin)->where('admin', 1)->exists()
        || !DB::table('clientes')->where('id', $id)->whereNull('archivado_at')
            ->whereNotNull('clave_sol_enc')->exists()) {
        $this->error('Revisa el ID del cliente y el administrador configurado.');
        return 1;
    }
    $this->warn('La ventana es una sesión real de SUNAT. Puede cambiar lecturas remotas.');
    $code = SunatController::ejecutar($id, $admin, true);
    $this->info($code === 0 ? 'Revisión completada.' : 'Revisión no completada. Código '.$code.'.');
    return $code === 0 ? 0 : 1;
})->purpose('Revisión visual puntual mediante el visor temporal de Docker');

if (!app()->environment('testing')) {
    return;
}

Artisan::command('signum:demo', function () {
    if (User::exists()) { return 0; }
    if (!app()->environment('local', 'testing') || DB::table('clientes')->exists()) {
        $this->error('La demo requiere una base local vacía.');
        return 1;
    }
    $password = $this->secret('Elige una contraseña local para la demo (mínimo 12 caracteres)');
    if (strlen((string) $password) < 12) {
        $this->error('La contraseña es demasiado corta.');
        return 1;
    }
    DB::transaction(function () use ($password) {
        foreach (['admin', 'equipo'] as $role) {
            $user = new User(['name'=>ucfirst($role), 'email'=>$role.'@signum.test', 'password'=>$password]);
            $user->admin = $role === 'admin';
            $user->save();
        }
        foreach (['Comercial Andina', 'Grupo Pacífico', 'Servicios del Sur'] as $i=>$nombre) {
            $id = DB::table('clientes')->insertGetId(['nombre'=>$nombre, 'ruc'=>sprintf('%011d', $i+1)]);
            if ($i === 0) {
                DB::table('asignaciones')->insert(['cliente_id'=>$id, 'user_id'=>$user->id]);
            }
            foreach (['Aviso de vencimiento', 'Constancia de recepción', 'Resolución de intendencia', 'Recordatorio de declaración', 'Comunicación informativa'] as $j=>$asunto) {
                DB::table('documentos')->insert(['cliente_id'=>$id, 'codigo'=>"demo-$j", 'asunto'=>$asunto,
                    'fecha'=>now()->subDays($i+$j), 'adjunto'=>$j%2===0, 'bandeja'=>$j<3?'notificaciones':'mensajes']);
            }
        }
    });
    $this->info('Demo creada. Usa admin@signum.test o equipo@signum.test.');
});
