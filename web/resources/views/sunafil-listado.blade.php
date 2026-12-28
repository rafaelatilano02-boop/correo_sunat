<div class="card hub-list">
    @forelse($listado as $fila)
        <div class="archived"><span><strong>{{ $fila->asunto }}</strong><small>Consultar en la casilla oficial para revisión legal</small></span><time>{{ $fila->fecha_texto ?: ($fila->fecha ?: 'Sin fecha') }}</time></div>
    @empty
        <div class="empty">Sin registros importados en esta categoría.</div>
    @endforelse
</div>
@if($listado->hasPages())
    <div class="pager"><span>{{ $listado->firstItem() }}–{{ $listado->lastItem() }} de {{ $listado->total() }}</span>@if($listado->previousPageUrl())<a href="{{ $listado->previousPageUrl() }}">Anterior</a>@endif @if($listado->nextPageUrl())<a href="{{ $listado->nextPageUrl() }}">Siguiente</a>@endif</div>
@endif
