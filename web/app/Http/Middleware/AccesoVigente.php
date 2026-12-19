<?php

namespace App\Http\Middleware;

use Closure;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Auth;

class AccesoVigente
{
    public function handle(Request $request, Closure $next)
    {
        $user = $request->user();
        if (!$user->admin && (!$user->activo || $user->version_acceso != $request->session()->get('version_acceso', 0))) {
            Auth::logout();
            $request->session()->invalidate();
            $request->session()->regenerateToken();
            return redirect('/ingresar');
        }
        return $next($request);
    }
}
