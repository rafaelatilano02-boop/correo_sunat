<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration {
    public function up(): void
    {
        Schema::table('clientes', fn (Blueprint $t) => $t->boolean('sunafil_habilitado')->default(false));
        Schema::table('revisiones', function (Blueprint $t): void {
            $t->string('entidad', 12)->default('SUNAT');
            $t->index(['cliente_id', 'entidad', 'id']);
        });
    }

    public function down(): void
    {
        Schema::table('revisiones', function (Blueprint $t): void {
            $t->dropIndex(['cliente_id', 'entidad', 'id']);
            $t->dropColumn('entidad');
        });
        Schema::table('clientes', fn (Blueprint $t) => $t->dropColumn('sunafil_habilitado'));
    }
};
