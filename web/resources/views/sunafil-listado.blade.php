<div class="card hub-list">
    @forelse($listado as $fila)
        @php($datos = json_decode($fila->sunafil_datos ?? 'null', true))
        <div class="archived">
            <span>
                <strong>{{ $fila->asunto }}</strong>
                @if(str_starts_with($fila->codigo, 'previas:'))
                    <small>Fecha de depósito · {{ $fila->fecha_texto ?: ($fila->fecha ?: 'Sin fecha') }}</small>
                    @foreach(['efectos'=>'Efectos del depósito', 'acuse'=>'Fecha de acuse de recibo', 'notificacion'=>'Fecha de notificación', 'plazo'=>'Plazo', 'fecha_limite'=>'Fecha límite de presentación'] as $clave => $rotulo)
                        @if(!empty($datos[$clave]))<small>{{ $rotulo }} · {{ $datos[$clave] }}</small>@endif
                    @endforeach
                    @foreach($archivosSunafil->get($fila->id, []) as $archivo)
                        <a href="{{ route('sunafil.archivo', ['id'=>$fila->id, 'archivo'=>$archivo->id]) }}">Descargar {{ $archivo->nombre }}</a>
                    @endforeach
                    @if(!empty($datos['archivos_pendientes']))<small>Hay archivos que debes consultar en la casilla oficial.</small>@endif
                @else
                    <small>Consultar en la casilla oficial para revisión legal</small>
                @endif
            </span>
            @unless(str_starts_with($fila->codigo, 'previas:'))
                <time>{{ $fila->fecha_texto ?: ($fila->fecha ?: 'Sin fecha') }}</time>
            @endunless
        </div>
    @empty
        <div class="empty">Sin registros importados en esta categoría.</div>
    @endforelse
</div>
@if($listado->hasPages())
    <div class="pager"><span>{{ $listado->firstItem() }}–{{ $listado->lastItem() }} de {{ $listado->total() }}</span>@if($listado->previousPageUrl())<a href="{{ $listado->previousPageUrl() }}">Anterior</a>@endif @if($listado->nextPageUrl())<a href="{{ $listado->nextPageUrl() }}">Siguiente</a>@endif</div>
@endif
