<div class="directory-head">
    <div><h1>Clientes</h1><p>{{ $clientes->count() }} {{ request()->filled('q') ? 'en la búsqueda' : 'en el directorio' }}</p></div>
    @if(auth()->user()->admin)
    <div class="actions"><a class="directory-button primary" href="{{ route('clientes.nuevo') }}">Registrar cliente</a></div>
    @endif
</div>
@if(session('estado'))<p class="note" role="status">{{ session('estado') }}</p>@endif
@if(session('aviso'))<p class="note warn" role="alert">{{ session('aviso') }}</p>@endif
@if(auth()->user()->admin)
<details class="card directory-import" @if($errors->has('archivo')) open @endif>
    <summary>Importar varios clientes</summary>
    <p>Descarga la plantilla, completa una fila por cliente y guarda el archivo como CSV UTF-8. Puedes subir hasta 500 filas.</p>
    @unless($sunat)<p>En este entorno deja vacíos los campos SOL.</p>@endunless
    @error('archivo')<p class="note warn" role="alert">{{ $message }}</p>@enderror
    <form method="post" action="/clientes/importar" enctype="multipart/form-data" class="actions">@csrf
        <a class="directory-button assisted" href="/clientes/plantilla">Descargar plantilla CSV</a>
        <label class="sr-only" for="archivo-clientes">Archivo CSV</label>
        <input id="archivo-clientes" type="file" name="archivo" accept=".csv,text/csv" required>
        <button class="primary">Importar clientes</button>
    </form>
</details>
@endif
<section class="card directory-list" aria-label="Directorio de clientes">
    <div class="toolbar">
        <form class="actions" action="/clientes">
            <label class="search"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#search"/></svg><input type="search" name="q" maxlength="150" value="{{ request('q') }}" placeholder="Nombre o RUC" aria-label="Buscar en el directorio"></label>
            <button class="assisted">Buscar</button>
        </form>
        @if($sunat && $clientes->isNotEmpty())
        <button type="button" class="assisted" id="sync-many">Sincronizar {{ request()->filled('q') ? 'resultados' : 'todos' }}</button>
        @endif
    </div>
    @if($sunat && $clientes->isNotEmpty())
        <label class="directory-notify"><input type="checkbox" id="sync-notify"> Avisarme al terminar la sincronización <small id="notify-state"></small></label>
    @endif
    @forelse($clientes as $c)
    <div class="directory-row">
        <a class="account" href="/?cliente={{ $c->id }}"><span class="avatar">{{ mb_strtoupper(mb_substr($c->nombre, 0, 2)) }}</span><span><strong>{{ $c->nombre }}</strong><small>RUC {{ $c->ruc }}</small></span></a>
        <span class="directory-count {{ $c->pendientes ? 'pill' : '' }}">{{ $c->pendientes }} sin leer</span>
        @if(auth()->user()->admin)
        <div class="actions directory-actions">
            @if($sunat)
            <form class="actions row-sync" data-current="{{ $c->id }}" method="post" action="/clientes/{{ $c->id }}/sincronizar">@csrf
                <button class="primary" @disabled(!$c->sincronizable)>Sincronizar</button>
                @if($visor)<button class="assisted" name="visor" value="1" @disabled(!$c->sincronizable)>Sincronizar con visor</button>@endif
                @if(PHP_OS_FAMILY === 'Windows')<button class="assisted" name="asistida" value="1" @disabled(!$c->sincronizable)>Con verificación</button>@endif
            </form>
            @endif
            <a class="directory-button assisted" href="{{ route('clientes.editar', ['cliente'=>$c->id]) }}">Editar</a>
            <form method="post" action="/clientes/{{ $c->id }}" data-confirm="¿Archivar este cliente? Puedes restaurarlo desde Configuración.">@csrf @method('DELETE')<button class="danger">Archivar</button></form>
        </div>
        @endif
    </div>
    @empty
    <div class="empty">{{ request()->filled('q') ? 'No hay clientes que coincidan.' : 'No hay clientes activos.' }}</div>
    @endforelse
</section>
@if($sunat && $clientes->isNotEmpty()) @include('sincronizacion') @endif
