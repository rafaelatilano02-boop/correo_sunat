<?php

namespace App\Http\Controllers;

use App\Models\User;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

class EquipoController extends Controller
{
    public function crear(Request $request)
    {
        abort_unless($request->user()->admin, 403);
        $request->merge(['email'=>strtolower($request->string('email')->trim())]);
        $datos = $request->validate([
            'name'=>'required|string|max:150',
            'email'=>'required|email|max:255|unique:users,email',
            'password'=>'required|string|min:12|max:72|confirmed',
        ], [
            'email.unique'=>'Ese correo ya está registrado.',
            'email.email'=>'Ingresa un correo válido.',
            'password.min'=>'Usa una contraseña de al menos 12 caracteres.',
            'password.confirmed'=>'Las contraseñas no coinciden.',
        ]);
        User::create($datos);
        return redirect('/configuracion')->with('estado', 'Trabajador registrado. Asigna sus clientes desde Editar cliente.');
    }

    public function estado(Request $request, int $id)
    {
        abort_unless($request->user()->admin, 403);
        $request->validate(['activo'=>'required|boolean']);
        $activo = $request->boolean('activo');
        abort_unless(DB::table('users')->where('id', $id)->where('admin', false)
            ->where('activo', !$activo)->update(['activo'=>$activo, 'updated_at'=>now(),
                'version_acceso'=>DB::raw('version_acceso + 1')]), 404);
        return redirect('/configuracion')->with('estado', $activo ? 'Trabajador reactivado.' : 'Acceso suspendido.');
    }
}
