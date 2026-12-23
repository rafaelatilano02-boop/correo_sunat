<div class="directory-head">
    <div><h1>Sincronización automática</h1><p>Última ejecución automática registrada por cliente. Horas de Perú.</p></div>
    <a class="directory-button assisted" href="{{ route('configuracion') }}">Configurar horario</a>
</div>
@if(!config('signum.automatico'))<p class="note warn">La automatización está desactivada en este entorno.</p>@endif
@if($horaDiaria)<p>Horario diario configurado: <strong>{{ substr($horaDiaria, 0, 5) }}</strong></p>@endif
<div class="card automation-list" aria-label="Revisiones automáticas por cliente">
    <div class="automation-row automation-heading" aria-hidden="true"><span>Cliente</span><span>Programación</span><span>Última revisión automática</span></div>
    @forelse($clientes as $c)
        <div class="automation-row">
            <a class="account" href="/?cliente={{ $c->id }}"><span><strong>{{ $c->nombre }}</strong><small>RUC {{ $c->ruc }}</small></span></a>
            <div class="automation-schedule">
                @if(!$c->sincronizable)
                    Sin credenciales SOL
                @elseif($horaDiaria)
                    Diaria a las {{ substr($horaDiaria, 0, 5) }}
                @elseif($c->intervalo_minutos)
                    Cada {{ $c->intervalo_minutos }} min
                @else
                    Solo manual
                @endif
            </div>
            <div class="automation-result">
                @if($c->fecha)
                    <strong class="automation-status automation-{{ $c->estado }}">{{ match($c->estado) {'ok'=>'Completada','parcial'=>'Parcial',default=>'Error'} }}</strong>
                    <time datetime="{{ \Carbon\Carbon::parse($c->fecha, 'UTC')->toISOString() }}">{{ \Carbon\Carbon::parse($c->fecha, 'UTC')->timezone('America/Lima')->format('d/m/Y H:i') }}</time>
                    <small>{{ $c->nuevas }} nuevos @if($c->motivo) · {{ $c->motivo }} @endif</small>
                @else
                    <span class="automation-schedule">Sin ejecución automática registrada</span>
                @endif
            </div>
        </div>
    @empty
        <p class="settings-empty">No hay clientes activos.</p>
    @endforelse
</div>
