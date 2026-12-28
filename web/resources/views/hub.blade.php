<!doctype html>
<html lang="es" data-theme="Azul">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Signum SOL · {{ ['panel'=>'Resumen','todos'=>'Todos los correos','clientes'=>'Clientes','automatizacion'=>'Automatización','sunafil'=>'SUNAFIL'][$tipo] }}</title>
<link rel="stylesheet" href="/panel.css?v=sunafil-categorias"><script src="/panel.js?v=sunafil-visor" defer></script></head>
<body>@include('simbolos')
<aside><div class="brand"><span><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#mail"/></svg></span>Signum SOL</div>
<nav class="global-nav"><a href="/panel" class="{{ $tipo==='panel'?'active':'' }}">Resumen</a><a href="/todos" class="{{ $tipo==='todos'?'active':'' }}">Todos los correos</a><a href="/clientes" class="{{ $tipo==='clientes'?'active':'' }}">Clientes</a><a href="{{ route('sunafil') }}" @if($tipo==='sunafil') class="active" aria-current="page" @endif>SUNAFIL</a>@if(auth()->user()->admin)<a href="{{ route('automatizacion') }}" @if($tipo==='automatizacion') class="active" aria-current="page" @endif>Automatización</a>@endif</nav>
<a class="add" href="{{ $tipo === 'sunafil' && $cliente ? '/?cliente='.$cliente->id : '/' }}">Abrir buzón</a>@if(auth()->user()->admin)<a class="add settings" href="/configuracion">Configuración</a>@endif
<div id="theme"><label for="palette">Tema</label><select id="palette">@foreach(['Azul','Esmeralda','Violeta','Terracota','Nocturno'] as $tema)<option>{{ $tema }}</option>@endforeach</select></div>
<footer>{{ auth()->user()->name }}<form action="/salir" method="post">@csrf<button>Salir</button></form></footer></aside>
<main class="workspace">
@if($tipo==='panel')
<h1>Resumen</h1><div class="hub-stats"><article class="card"><strong>{{ $pendientes }}</strong><span>Correos sin leer</span></article><article class="card"><strong>{{ $clientes->count() }}</strong><span>Clientes asignados</span></article><article class="card"><strong>{{ $recientes->count() }}</strong><span>Revisiones con incidencias</span></article></div>
<h2>Clientes</h2><div class="card hub-list">@forelse($clientes as $c)<a class="archived" href="/?cliente={{ $c->id }}"><span><strong>{{ $c->nombre }}</strong><small>RUC {{ $c->ruc }}</small></span><b>{{ $c->pendientes }} sin leer</b></a>@empty<div class="empty">No hay clientes asignados.</div>@endforelse</div>
<h2>Revisiones que requieren atención</h2><div class="card hub-list">@forelse($recientes as $r)<a class="archived" href="/?cliente={{ $r->cliente_id }}"><span><strong>{{ $r->nombre }} · {{ ucfirst($r->estado) }}</strong><small>{{ $r->motivo ?: 'La revisión terminó con incidencias' }}</small></span><time>{{ \Carbon\Carbon::parse($r->fecha)->timezone('America/Lima')->format('d/m H:i') }}</time></a>@empty<div class="empty">No hay errores ni revisiones parciales recientes.</div>@endforelse</div>
@elseif($tipo==='clientes')
@include('directorio')
@elseif($tipo==='automatizacion')
@include('automatizacion')
@elseif($tipo==='sunafil')
@include('sunafil')
@else
<h1>Todos los correos</h1><form class="toolbar card" action="/todos"><label class="search"><input name="q" value="{{ request('q') }}" placeholder="Buscar asunto, cliente o RUC"></label><select name="bandeja" onchange="this.form.submit()"><option value="todos">Ambos buzones</option><option value="notificaciones" @selected(request('bandeja')==='notificaciones')>Notificaciones</option><option value="mensajes" @selected(request('bandeja')==='mensajes')>Mensajes</option></select><select name="filtro" onchange="this.form.submit()"><option value="todos">Todos</option><option value="pendientes" @selected(request('filtro')==='pendientes')>Sin leer</option><option value="adjuntos" @selected(request('filtro')==='adjuntos')>Con adjunto</option></select><button class="primary">Buscar</button></form>
<div class="card hub-list">@forelse($filas as $f)<a class="archived {{ $f->leido_at?'':'hub-unread' }}" href="/documentos/{{ $f->id }}"><span><strong>{{ $f->asunto }}</strong><small>{{ $f->cliente_nombre }} · {{ $f->cliente_ruc }} · {{ ucfirst($f->bandeja) }} @if($f->adjunto) · 📎 @endif</small></span><time>{{ $f->fecha_texto ?: ($f->fecha ?: 'Sin fecha') }}</time></a>@empty<div class="empty">No hay correos que coincidan.</div>@endforelse</div>
<div class="pager"><span>{{ $filas->firstItem()??0 }}–{{ $filas->lastItem()??0 }} de {{ $filas->total() }}</span>@if($filas->previousPageUrl())<a href="{{ $filas->previousPageUrl() }}">Anterior</a>@endif @if($filas->nextPageUrl())<a href="{{ $filas->nextPageUrl() }}">Siguiente</a>@endif</div>
@endif
</main></body></html>
