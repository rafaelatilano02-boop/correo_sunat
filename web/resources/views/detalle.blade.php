<!doctype html>
<html lang="es" data-theme="Azul">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mensaje · Signum SOL</title>
<link rel="stylesheet" href="/panel.css">
</head>
<body class="reader">
<section class="mail-detail">
<a href="/?cliente={{ $doc->cliente_id }}&bandeja={{ $doc->bandeja }}">← Volver a {{ ucfirst($doc->bandeja) }}</a>
<p class="eyebrow">{{ $cliente }} · {{ $doc->fecha_texto ?: $doc->fecha }}</p>
<h1>{{ $doc->asunto }}</h1>
@if(session('estado'))<p class="note" role="status">{{ session('estado') }}</p>@endif
@if(session('aviso'))<p class="note warn" role="alert">{{ session('aviso') }}</p>@endif
<section class="card mail-content">
@if($detalle)
<small>Importado el {{ \Carbon\Carbon::parse($detalle->importado_at,'UTC')->timezone('America/Lima')->format('d/m/Y H:i') }}</small>
<div class="mail-text">{{ $detalle->cuerpo }}</div>
@else
<p>{{ $importar ? 'El contenido aún no se ha importado.' : 'El administrador aún no ha importado el contenido.' }}</p>
@endif
@if($doc->adjunto || count($archivos) || $detalle?->incompleto)
<h2>Adjuntos</h2>
@foreach($archivos as $file)
<div class="archived">
<div>{{ $file->nombre }}<small>{{ number_format($file->bytes/1024,1) }} KB</small></div>
<div class="actions">
@if(str_ends_with(strtolower($file->nombre), '.pdf'))
<a href="/documentos/{{ $doc->id }}/archivos/{{ $file->id }}?ver=1" target="_blank" rel="noopener">Ver PDF</a>
@endif
<a href="/documentos/{{ $doc->id }}/archivos/{{ $file->id }}">Descargar</a>
</div></div>
@endforeach
@if($detalle?->incompleto)<p class="note warn">Hay adjuntos pendientes de verificar en SOL. Se conservan los archivos ya importados.</p>
@elseif(!$archivos->count())<p>Pendiente de importación.</p>@endif
@endif
</section>
@if($importar)
<form method="post" action="/documentos/{{ $doc->id }}/importar" class="import-mail">@csrf
<p>Consultar este correo en SOL puede marcarlo como leído allí. La lectura del equipo se mantiene.</p>
<button class="primary">{{ $detalle ? 'Actualizar desde SUNAT' : 'Importar mensaje y adjuntos' }}</button>
@if(PHP_OS_FAMILY === 'Windows')<button class="assisted" name="asistida" value="1">Con verificación</button>@endif
</form>
@endif
@if(!$doc->leido_at)
<form method="post" action="/leer/{{ $doc->id }}">@csrf<button class="assisted">Marcar leído para el equipo</button></form>
@else<p>Leído por el equipo</p>@endif
</section></body></html>
