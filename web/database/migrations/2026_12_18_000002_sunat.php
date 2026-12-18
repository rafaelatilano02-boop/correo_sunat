<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration {
    public function up(): void
    {
        Schema::table('clientes', function (Blueprint $t) {
            $t->string('usuario_sol', 60)->nullable();
            $t->text('clave_sol_enc')->nullable();
        });
        Schema::table('documentos', function (Blueprint $t) {
            $t->dateTime('fecha')->nullable()->change();
            $t->boolean('notificado_usuario')->default(false);
            $t->string('estado_lectura')->nullable();
            $t->string('fecha_texto')->nullable();
        });
        Schema::create('revisiones', function (Blueprint $t) {
            $t->id();
            $t->foreignId('cliente_id')->constrained('clientes');
            $t->foreignId('user_id')->constrained('users');
            $t->dateTime('fecha');
            $t->string('estado');
            $t->string('motivo')->nullable();
            $t->integer('nuevas');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('revisiones');
        Schema::table('documentos', fn (Blueprint $t) => $t->dropColumn(['notificado_usuario','estado_lectura','fecha_texto']));
        Schema::table('clientes', fn (Blueprint $t) => $t->dropColumn(['usuario_sol','clave_sol_enc']));
    }
};
