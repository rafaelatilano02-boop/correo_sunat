<?php

use App\Http\Controllers\BuzonController;
use App\Http\Controllers\SunatController;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Auth;
use Illuminate\Support\Facades\Route;

Route::view('/ingresar', 'login')->name('login');
Route::post('/ingresar', function (Request $request) {
    $credentials = $request->validate(['email'=>'required|email', 'password'=>'required|string']);
    if (!Auth::attempt($credentials)) {
        return back()->withErrors(['email'=>'Revisa el correo y la contraseña.']);
    }
    $request->session()->regenerate();
    return redirect('/');
})->middleware('throttle:5,1');

Route::middleware('auth')->group(function () {
    Route::get('/', [BuzonController::class, 'index']);
    Route::get('/clientes/nuevo', [BuzonController::class, 'index'])->name('clientes.nuevo');
    Route::post('/clientes', [BuzonController::class, 'guardar']);
    Route::get('/clientes/editar', [BuzonController::class, 'index'])->name('clientes.editar');
    Route::patch('/clientes/{id}', [BuzonController::class, 'actualizar'])->whereNumber('id');
    Route::post('/clientes/{id}/sincronizar', [SunatController::class, 'sincronizar'])->whereNumber('id');
    Route::get('/configuracion', [BuzonController::class, 'index'])->name('configuracion');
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
