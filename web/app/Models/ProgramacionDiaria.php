<?php

namespace App\Models;

use Illuminate\Database\Query\Builder;
use Illuminate\Support\Facades\DB;

class ProgramacionDiaria
{
    public static function para(string $entidad): Builder
    {
        return DB::table('programacion_diaria')->where('id', self::id($entidad));
    }

    public static function id(string $entidad): int
    {
        return match ($entidad) {
            'SUNAT' => 1,
            'SUNAFIL' => 2,
        };
    }
}
