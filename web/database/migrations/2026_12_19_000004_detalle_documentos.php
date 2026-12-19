<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration {
    public function up(): void
    {
        Schema::create('documento_detalles', function (Blueprint $t) {
            $t->foreignId('documento_id')->primary()->constrained('documentos')->cascadeOnDelete();
            $t->longText('cuerpo');
            $t->dateTime('importado_at');
            $t->boolean('incompleto');
        });
        Schema::create('documento_archivos', function (Blueprint $t) {
            $t->id();
            $t->foreignId('documento_id')->constrained('documentos')->cascadeOnDelete();
            $t->string('nombre');
            $t->char('sha256', 64);
            $t->unsignedInteger('bytes');
            $t->longText('contenido');
            $t->unique(['documento_id','sha256']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('documento_archivos');
        Schema::dropIfExists('documento_detalles');
    }
};
