<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration {
    public function up(): void
    {
        Schema::create('documento_etiquetas', function (Blueprint $table) {
            $table->foreignId('documento_id')->constrained('documentos')->cascadeOnDelete();
            $table->string('nombre', 150);
            $table->char('color', 7);
            $table->primary(['documento_id', 'nombre']);
            $table->index('nombre');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('documento_etiquetas');
    }
};
