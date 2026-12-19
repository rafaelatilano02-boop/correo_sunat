<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration {
    public function up(): void
    {
        Schema::table('documento_archivos', fn (Blueprint $t) => $t->string('origen', 16)->default('adjunto'));
        Schema::table('documento_detalles', fn (Blueprint $t) => $t->boolean('enlaces_revisados')->default(false));
    }

    public function down(): void
    {
        Schema::table('documento_detalles', fn (Blueprint $t) => $t->dropColumn('enlaces_revisados'));
        Schema::table('documento_archivos', fn (Blueprint $t) => $t->dropColumn('origen'));
    }
};
