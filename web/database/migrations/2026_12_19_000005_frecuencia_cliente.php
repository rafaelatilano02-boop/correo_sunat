<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration {
    public function up(): void
    {
        Schema::table('clientes', fn (Blueprint $t) => $t->unsignedSmallInteger('intervalo_minutos')->default(0));
        Schema::table('revisiones', fn (Blueprint $t) => $t->index(['cliente_id','fecha']));
    }

    public function down(): void
    {
        Schema::table('revisiones', fn (Blueprint $t) => $t->dropIndex(['cliente_id','fecha']));
        Schema::table('clientes', fn (Blueprint $t) => $t->dropColumn('intervalo_minutos'));
    }
};
