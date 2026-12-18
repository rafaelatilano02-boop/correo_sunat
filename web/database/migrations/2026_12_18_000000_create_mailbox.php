<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration {
    public function up(): void
    {
        Schema::table('users', fn (Blueprint $t) => $t->boolean('admin')->default(false));
        Schema::create('clientes', function (Blueprint $t) {
            $t->id();
            $t->string('ruc', 11)->unique();
            $t->string('nombre');
        });
        Schema::create('asignaciones', function (Blueprint $t) {
            $t->foreignId('cliente_id')->constrained('clientes');
            $t->foreignId('user_id')->constrained();
            $t->primary(['user_id', 'cliente_id']);
        });
        Schema::create('documentos', function (Blueprint $t) {
            $t->id();
            $t->foreignId('cliente_id')->constrained('clientes');
            $t->string('entidad', 12)->default('SUNAT');
            $t->string('bandeja', 20);
            $t->string('codigo', 120);
            $t->unique(['cliente_id', 'entidad', 'bandeja', 'codigo']);
            $t->string('asunto');
            $t->dateTime('fecha');
            $t->boolean('adjunto')->default(false);
            $t->foreignId('lector_id')->nullable()->constrained('users');
            $t->dateTime('leido_at')->nullable();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('documentos');
        Schema::dropIfExists('asignaciones');
        Schema::dropIfExists('clientes');
        Schema::table('users', fn (Blueprint $t) => $t->dropColumn('admin'));
    }
};
