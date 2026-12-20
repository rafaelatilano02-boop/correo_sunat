<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration {
    public function up(): void
    {
        Schema::create('programacion_diaria', function (Blueprint $t) {
            $t->unsignedTinyInteger('id')->primary();
            $t->string('hora', 5);
            $t->dateTime('updated_at'); // UTC, sin conversión de zona por MariaDB.
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('programacion_diaria');
    }
};
