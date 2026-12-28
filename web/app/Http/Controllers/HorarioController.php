<?php

namespace App\Http\Controllers;

use App\Models\ProgramacionDiaria;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

class HorarioController extends Controller
{
    public function guardar(Request $request, string $entidad = 'SUNAT')
    {
        abort_unless($request->user()->admin, 403);
        abort_unless(Schema::hasTable('programacion_diaria'), 503);
        $datos = $request->validateWithBag($entidad === 'SUNAFIL' ? 'sunafil' : 'default', [
            'activo' => 'nullable|boolean',
            'hora' => 'required|date_format:H:i',
        ]);
        if ($request->boolean('activo')) {
            $actual = ProgramacionDiaria::para($entidad)->first();
            if (!$actual || $actual->hora !== $datos['hora']) {
                DB::table('programacion_diaria')->upsert([
                    'id' => ProgramacionDiaria::id($entidad),
                    'hora' => $datos['hora'], 'updated_at' => now('UTC'),
                ], ['id'], ['hora', 'updated_at']);
            }
        } else {
            ProgramacionDiaria::para($entidad)->delete();
        }
        return redirect('/configuracion')->with('estado', "Horario de {$entidad} guardado.");
    }
}
