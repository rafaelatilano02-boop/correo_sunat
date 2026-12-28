<?php

use App\Http\Controllers\BuzonController;
use App\Http\Controllers\SunatController;
use App\Http\Controllers\EquipoController;
use App\Http\Controllers\HorarioController;
use App\Http\Middleware\AccesoVigente;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Auth;
use Illuminate\Support\Facades\Route;

Route::view('/ingresar', 'login')->name('login');
Route::post('/ingresar', function (Request $request) {
    $credentials = $request->validate(['email'=>'required|email', 'password'=>'required|string']);
    if (!Auth::attempt($credentials + ['activo'=>true])) {
        return back()->withErrors(['email'=>'Revisa el correo y la contraseña.']);
    }
    $request->session()->regenerate();
    $request->session()->put('version_acceso', Auth::user()->version_acceso);
    return redirect('/');
})->middleware('throttle:5,1');

Route::middleware(['auth', AccesoVigente::class])->group(function () {
    Route::post('/trabajadores', [EquipoController::class, 'crear']);
    Route::patch('/trabajadores/{id}', [EquipoController::class, 'estado'])->whereNumber('id');
    Route::patch('/trabajadores/{id}/credenciales', [EquipoController::class, 'actualizar'])->whereNumber('id');
    Route::delete('/trabajadores/{id}', [EquipoController::class, 'eliminar'])->whereNumber('id');
    Route::get('/', [BuzonController::class, 'index']);
    Route::get('/panel', [BuzonController::class, 'resumen'])->name('panel');
    Route::get('/automatizacion', [BuzonController::class, 'automatizacion'])->name('automatizacion');
    Route::get('/sunafil', [BuzonController::class, 'sunafil'])->name('sunafil');
    Route::patch('/sunafil/{id}', [BuzonController::class, 'autorizarSunafil'])->whereNumber('id');
    Route::post('/sunafil/{id}/sincronizar', [SunatController::class, 'sincronizarSunafil'])->whereNumber('id');
    Route::get('/sunafil/documentos/{id}/archivos/{archivo}', [BuzonController::class, 'archivoSunafil'])
        ->whereNumber(['id','archivo'])->name('sunafil.archivo');
    Route::get('/todos', [BuzonController::class, 'unificado'])->name('unificado');
    Route::get('/documentos/{id}', [BuzonController::class, 'detalle'])->whereNumber('id');
    Route::post('/documentos/{id}/importar', [SunatController::class, 'importar'])->whereNumber('id');
    Route::get('/documentos/{id}/archivos/{archivo}', [BuzonController::class, 'archivo'])->whereNumber(['id','archivo']);
    Route::get('/clientes/nuevo', [BuzonController::class, 'index'])->name('clientes.nuevo');
    Route::get('/clientes', [BuzonController::class, 'directorio'])->name('clientes.lista');
    Route::get('/clientes/plantilla', [BuzonController::class, 'plantilla']);
    Route::post('/clientes/importar', [BuzonController::class, 'importarClientes']);
    Route::post('/clientes', [BuzonController::class, 'guardar']);
    Route::get('/clientes/editar', [BuzonController::class, 'index'])->name('clientes.editar');
    Route::patch('/clientes/{id}', [BuzonController::class, 'actualizar'])->whereNumber('id');
    Route::post('/clientes/{id}/sincronizar', [SunatController::class, 'sincronizar'])->whereNumber('id');
    Route::get('/configuracion', [BuzonController::class, 'index'])->name('configuracion');
    Route::post('/configuracion/horario/{entidad?}', [HorarioController::class, 'guardar'])
        ->whereIn('entidad', ['SUNAT', 'SUNAFIL'])->name('horario.guardar');
    Route::delete('/clientes/{id}', [BuzonController::class, 'archivar'])->whereNumber('id');
    Route::post('/clientes/{id}/restaurar', [BuzonController::class, 'restaurar'])->whereNumber('id');
    Route::post('/leer/{id}', [BuzonController::class, 'leer'])->whereNumber('id');
    Route::post('/clientes/{id}/leer-todos', [BuzonController::class, 'leerTodos'])->whereNumber('id');
    Route::post('/salir', function (Request $request) {
        Auth::logout();
        $request->session()->invalidate();
        $request->session()->regenerateToken();
        return redirect('/ingresar');
    });
});
