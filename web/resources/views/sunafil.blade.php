<div class="directory-head">
    <div><h1>Casilla SUNAFIL</h1><p>Resumen de la primera página de cada categoría.</p></div>
    <a class="directory-button assisted" href="https://casillaelectronica.sunafil.gob.pe/si.inbox/Login/SUNAT" target="_blank" rel="noopener noreferrer">Abrir casilla oficial</a>
</div>
@if(session('estado'))<p class="note" role="status">{{ session('estado') }}</p>@endif
@if(session('aviso'))<p class="note warn" role="alert">{{ session('aviso') }}</p>@endif
@if($cliente)
<div class="toolbar card">
    <form class="actions sunafil-select" action="{{ route('sunafil') }}">
        <label for="sunafil-cliente">Cliente</label>
        <select id="sunafil-cliente" name="cliente">
            @foreach($clientes as $c)<option value="{{ $c->id }}" @selected($c->id === $cliente->id)>{{ $c->nombre }} · {{ $c->ruc }}</option>@endforeach
        </select>
        @if(request()->has('categoria'))<input type="hidden" name="categoria" value="{{ $categoria }}">@endif
        <button class="assisted">Ver resumen</button>
    </form>
    @if(auth()->user()->admin)
        <div class="actions">
            <form method="post" action="/sunafil/{{ $cliente->id }}">@csrf @method('PATCH')
                <button class="assisted" name="habilitado" value="{{ $cliente->sunafil_habilitado ? 0 : 1 }}">{{ $cliente->sunafil_habilitado ? 'Deshabilitar SUNAFIL' : 'Habilitar SUNAFIL' }}</button>
            </form>
            @if($sunafil && $cliente->sunafil_habilitado && $cliente->sincronizable)
                <form id="sync" data-current="{{ $cliente->id }}" data-entidad="sunafil" action="/sunafil/{{ $cliente->id }}/sincronizar" method="post">@csrf
                    <button class="primary">Consultar resumen</button>
                    @if(\App\Http\Controllers\SunatController::visorSunafilDisponible())
                        <button class="assisted" name="visor" value="1">Consultar con visor</button>
                    @endif
                </form>
            @endif
        </div>
    @endif
</div>
@if(auth()->user()->admin && !$sunafil)<p class="note warn">La consulta de SUNAFIL está desactivada en este entorno.</p>@endif
@if(auth()->user()->admin && $sunafil && $cliente->sunafil_habilitado && !$cliente->sincronizable)<p class="note warn">Registra las credenciales SOL del cliente desde Editar cliente.</p>@endif
@if($revision)
    <p class="note {{ $revision->estado === 'ok' ? '' : 'warn' }}">Última consulta · {{ \Carbon\Carbon::parse($revision->fecha, 'UTC')->timezone('America/Lima')->format('d/m/Y H:i') }} · {{ $revision->estado }} · {{ $revision->nuevas }} nuevas @if($revision->motivo) · {{ $revision->motivo }} @endif</p>
@endif
@if(auth()->user()->admin && $sunafil && $cliente->sunafil_habilitado && $cliente->sincronizable)
    <p><label><input type="checkbox" id="sync-notify"> Avisarme al terminar <small id="notify-state"></small></label></p>
    @include('sincronizacion', ['clientes'=>collect([$cliente])])
@endif
<nav class="filters sunafil-categorias" aria-label="Categorías de SUNAFIL">
    @foreach($categorias as $clave => $rotulo)
        <a class="directory-button assisted" href="{{ route('sunafil', ['cliente'=>$cliente->id, 'categoria'=>$clave]) }}" @if($clave === $categoria) aria-current="page" @endif>{{ $rotulo }} <span class="pill">{{ $totales[$clave] }}</span></a>
    @endforeach
</nav>
<section aria-labelledby="sunafil-categoria">
    <h2 id="sunafil-categoria">{{ $categorias[$categoria] }}</h2>
    @include('sunafil-listado', ['listado'=>$filas])
</section>
@if($historicas)
    <details @if(request()->has('historicas')) open @endif>
        <summary>Registros anteriores sin categoría ({{ $historicas->total() }})</summary>
        @include('sunafil-listado', ['listado'=>$historicas])
    </details>
@endif
@else
<div class="card empty">No hay clientes activos para consultar.</div>
@endif
