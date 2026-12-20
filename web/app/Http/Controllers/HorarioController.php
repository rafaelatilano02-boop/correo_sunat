<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

class HorarioController extends Controller
{
    public function guardar(Request $request)
    {
        abort_unless($request->user()->admin, 403);
        abort_unless(Schema::hasTable('programacion_diaria'), 503);
        $datos = $request->validate([
            'activo' => 'nullable|boolean',
            'hora' => 'required|date_format:H:i',
        ]);
        if ($request->boolean('activo')) {
            $actual = DB::table('programacion_diaria')->where('id', 1)->first();
            if (!$actual || $actual->hora !== $datos['hora']) {
                DB::table('programacion_diaria')->updateOrInsert(['id' => 1], [
                    'hora' => $datos['hora'], 'updated_at' => now('UTC'),
                ]);
            }
        } else {
            DB::table('programacion_diaria')->where('id', 1)->delete();
        }
        return redirect('/configuracion')->with('estado', 'Horario de sincronización guardado.');
    }
}
