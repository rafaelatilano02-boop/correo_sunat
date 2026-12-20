<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration {
    public function up(): void
    {
        Schema::create('documento_lecturas', function (Blueprint $t) {
            $t->foreignId('documento_id')->constrained('documentos');
            $t->foreignId('user_id')->constrained('users');
            $t->dateTime('abierto_at'); // UTC
            $t->primary(['documento_id', 'user_id']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('documento_lecturas');
    }
};
