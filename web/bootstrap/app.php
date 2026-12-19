<?php

use Illuminate\Foundation\Application;
use Illuminate\Foundation\Configuration\Exceptions;
use Illuminate\Foundation\Configuration\Middleware;

// Git excluye storage completo, incluso las carpetas vacías de Laravel.
foreach (['framework/views', 'framework/sessions', 'framework/cache/data', 'logs'] as $path) {
    $dir = __DIR__.'/../storage/'.$path;
    if (!is_dir($dir) && !mkdir($dir, 0700, true) && !is_dir($dir)) {
        throw new RuntimeException('No se pudo preparar el almacenamiento local de Laravel.');
    }
}

return Application::configure(basePath: dirname(__DIR__))
    ->withRouting(
        web: __DIR__.'/../routes/web.php',
        commands: __DIR__.'/../routes/console.php',
        health: '/up',
    )
    ->withMiddleware(function (Middleware $middleware): void {
        // El contenedor web solo recibe tráfico externo del proxy Docker.
        if (getenv('SIGNUM_TRUST_PROXY') === 'true') {
            $middleware->trustProxies(at: '*');
            $middleware->trustHosts(at: ['^buzon\\.erpfcs\\.com$'], subdomains: false);
        }
    })
    ->withExceptions(function (Exceptions $exceptions): void {
        //
    })->create();
