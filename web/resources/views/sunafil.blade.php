@if($cliente)
<header>
    <div class="account"><span class="avatar">{{ mb_strtoupper(mb_substr($cliente->nombre,0,2)) }}</span>
        <div><strong>{{ $cliente->nombre }}</strong><small>RUC {{ $cliente->ruc }}</small></div>
    </div>
    @if(auth()->user()->admin)
        <div class="actions">
            @if($sunafil && $cliente->sunafil_habilitado && $cliente->sincronizable)
                <form class="actions" id="sync" data-current="{{ $cliente->id }}" data-entidad="sunafil" action="/sunafil/{{ $cliente->id }}/sincronizar" method="post">@csrf
                    <label><input type="checkbox" name="adjuntos_sunafil" value="1"> Incluir PDF y adjuntos de Acciones Previas</label>
                    <button class="primary">Consultar resumen</button>
                    @if(\App\Http\Controllers\SunatController::visorSunafilDisponible())
                        <button class="assisted" name="visor" value="1">Consultar con visor</button>
                    @endif
                </form>
            @endif
            <a href="{{ route('clientes.editar', ['cliente'=>$cliente->id]) }}">Editar cliente</a>
        </div>
    @endif
</header>
<section class="workspace">
<div class="directory-head">
    <h1>Casilla SUNAFIL</h1>
    <a class="directory-button assisted" href="https://casillaelectronica.sunafil.gob.pe/si.inbox/Login/SUNAT" target="_blank" rel="noopener noreferrer">Abrir casilla oficial</a>
</div>
@if(session('estado'))<p class="note" role="status">{{ session('estado') }}</p>@endif
@if(session('aviso'))<p class="note warn" role="alert">{{ session('aviso') }}</p>@endif
@if(auth()->user()->admin && !$sunafil)<p class="note warn">La consulta de SUNAFIL está desactivada en este entorno.</p>@endif
@if(auth()->user()->admin && $sunafil && !$cliente->sunafil_habilitado)<p class="note warn">Habilita la consulta de SUNAFIL en Editar cliente.</p>@endif
@if(auth()->user()->admin && $sunafil && $cliente->sunafil_habilitado && !$cliente->sincronizable)<p class="note warn">Registra las credenciales SOL del cliente desde Editar cliente.</p>@endif
@if($revision)
    <p class="note {{ $revision->estado === 'ok' ? '' : 'warn' }}">Última consulta · {{ \Carbon\Carbon::parse($revision->fecha, 'UTC')->timezone('America/Lima')->format('d/m/Y H:i') }} · {{ $revision->origen === 'automatica' ? 'Automática' : 'Manual' }} · {{ $revision->estado }} · {{ $revision->nuevas }} nuevas @if($revision->motivo) · {{ $revision->motivo }} @endif</p>
@endif
@if(auth()->user()->admin && $sunafil && $cliente->sunafil_habilitado && $cliente->sincronizable)
    <p><label><input type="checkbox" id="sync-notify"> Avisarme al terminar <small id="notify-state"></small></label></p>
    @include('sincronizacion', ['clientes'=>collect([$cliente])])
@endif
<nav class="filters sunafil-categorias" aria-label="Categorías de SUNAFIL">
    @foreach($categorias as $clave => $rotulo)
        <a class="directory-button assisted" href="{{ route('sunafil', ['cliente'=>$cliente->id, 'categoria'=>$clave]) }}" @if($clave === $categoria) aria-current="page" @endif>{{ $rotulo }} <span class="pill">{{ $totalesCategorias[$clave] }}</span></a>
    @endforeach
</nav>
<section aria-labelledby="sunafil-categoria">
    <h2 id="sunafil-categoria">{{ $categorias[$categoria] }}</h2>
    @include('sunafil-listado', ['listado'=>$filas, 'esPrevias'=>$categoria === 'previas', 'tituloListado'=>$categorias[$categoria]])
</section>
@if($historicas)
    <details @if(request()->has('historicas')) open @endif>
        <summary>Registros anteriores sin categoría ({{ $historicas->total() }})</summary>
        @include('sunafil-listado', ['listado'=>$historicas, 'tituloListado'=>'Registros anteriores sin categoría'])
    </details>
@endif
</section>
@else
<div class="card empty">No hay clientes activos para consultar.</div>
@endif
