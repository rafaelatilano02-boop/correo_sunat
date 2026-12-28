@php
    $esPrevias = $esPrevias ?? false;
    $columnas = [
        'efectos'=>'Efectos del depósito', 'acuse'=>'Acuse de recibo',
        'notificacion'=>'Fecha de notificación', 'plazo'=>'Plazo', 'fecha_limite'=>'Fecha límite',
    ];
@endphp
@if($listado->isNotEmpty())
    <div class="card sunafil-listado" role="region" aria-label="{{ $tituloListado }}" tabindex="0">
        <table class="sunafil-tabla {{ $esPrevias ? 'sunafil-tabla-previas' : '' }}">
            <caption class="sr-only">{{ $tituloListado }}</caption>
            <thead><tr>
                <th scope="col">Asunto</th>
                <th scope="col">Fecha de depósito</th>
                @if($esPrevias)
                    @foreach($columnas as $rotulo)<th scope="col">{{ $rotulo }}</th>@endforeach
                @endif
                <th scope="col">{{ $esPrevias ? 'Adjuntos' : 'Revisión' }}</th>
            </tr></thead>
            <tbody>
            @foreach($listado as $fila)
                @php
                    $datos = $esPrevias ? json_decode($fila->sunafil_datos ?? 'null', true) : null;
                @endphp
                <tr>
                    <th scope="row">{{ $fila->asunto }}</th>
                    <td class="sunafil-valor">{{ $fila->fecha_texto ?: ($fila->fecha ?: '—') }}</td>
                    @if($esPrevias)
                        @foreach($columnas as $clave => $rotulo)<td class="sunafil-valor">{{ $datos[$clave] ?? '—' }}</td>@endforeach
                        <td class="sunafil-adjuntos">
                            @forelse($archivosSunafil->get($fila->id, []) as $archivo)
                                <a href="{{ route('sunafil.archivo', ['id'=>$fila->id, 'archivo'=>$archivo->id]) }}" aria-label="Descargar {{ $archivo->nombre }}">{{ $archivo->nombre }}</a>
                            @empty
                                @empty($datos['archivos_pendientes'])<span>—</span>@endempty
                            @endforelse
                            @if(!empty($datos['archivos_pendientes']))<small>Consultar en la casilla oficial</small>@endif
                        </td>
                    @else
                        <td>Consultar en la casilla oficial</td>
                    @endif
                </tr>
            @endforeach
            </tbody>
        </table>
    </div>
@else
    <div class="card empty">Sin registros importados en esta categoría.</div>
@endif
@if($listado->hasPages())
    <div class="pager"><span>{{ $listado->firstItem() }}–{{ $listado->lastItem() }} de {{ $listado->total() }}</span>@if($listado->previousPageUrl())<a href="{{ $listado->previousPageUrl() }}">Anterior</a>@endif @if($listado->nextPageUrl())<a href="{{ $listado->nextPageUrl() }}">Siguiente</a>@endif</div>
@endif
