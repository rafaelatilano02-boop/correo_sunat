<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration {
    public function up(): void
    {
        Schema::table('clientes', function (Blueprint $t) {
            $t->timestamp('archivado_at')->nullable();
            $t->foreignId('archivado_por')->nullable()->constrained('users');
        });
    }

    public function down(): void
    {
        Schema::table('clientes', function (Blueprint $t) {
            $t->dropConstrainedForeignId('archivado_por');
            $t->dropColumn('archivado_at');
        });
    }
};
