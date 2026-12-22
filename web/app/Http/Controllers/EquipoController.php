<?php

namespace App\Http\Controllers;

use App\Models\User;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;
use Illuminate\Validation\Rule;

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
        abort_unless(DB::table('users')->where('id', $id)->where('admin', false)->whereNull('retirado_at')
            ->where('activo', !$activo)->update(['activo'=>$activo, 'updated_at'=>now(),
                'version_acceso'=>DB::raw('version_acceso + 1')]), 404);
        return redirect('/configuracion')->with('estado', $activo ? 'Trabajador reactivado.' : 'Acceso suspendido.');
    }

    public function actualizar(Request $request, int $id)
    {
        abort_unless($request->user()->admin, 403);
        $request->merge(['email'=>strtolower($request->string('email')->trim())]);
        $datos = $request->validateWithBag('trabajador'.$id, [
            'name'=>'required|string|max:150',
            'email'=>['required','email','max:255',Rule::unique('users')->ignore($id)],
            'password'=>'nullable|string|min:12|max:72|confirmed',
        ]);
        DB::transaction(function () use ($datos, $id) {
            $usuario = User::where('admin', false)->whereNull('retirado_at')->lockForUpdate()->findOrFail($id);
            $usuario->fill(array_filter($datos, static fn ($valor) => $valor !== null));
            if ($usuario->isDirty(['email', 'password'])) {
                $usuario->version_acceso++;
                $usuario->remember_token = null;
            }
            $usuario->save();
        });
        return redirect('/configuracion')->with('estado', 'Trabajador actualizado.');
    }

    public function eliminar(Request $request, int $id)
    {
        abort_unless($request->user()->admin, 403);
        DB::transaction(function () use ($id) {
            $usuario = User::where('admin', false)->whereNull('retirado_at')->lockForUpdate()->findOrFail($id);
            $usuario->email = Str::uuid().'@retirado.invalid';
            $usuario->password = Str::random(48);
            $usuario->remember_token = null;
            $usuario->activo = false;
            $usuario->retirado_at = now();
            $usuario->version_acceso++;
            $usuario->save();
            DB::table('asignaciones')->where('user_id', $id)->delete();
        });
        return redirect('/configuracion')->with('estado', 'Trabajador eliminado. Se conserva su historial de lecturas.');
    }
}
