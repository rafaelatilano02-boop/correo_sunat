<!doctype html>
<html lang="es" data-theme="Azul">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mensaje · Signum SOL</title>
<link rel="stylesheet" href="/panel.css">
<script>document.documentElement.dataset.theme=localStorage.getItem('signum.theme') || 'Azul';</script>
</head>
<body class="reader">
<section class="mail-detail">
<a href="/?cliente={{ $doc->cliente_id }}&bandeja={{ $doc->bandeja }}">← Volver a {{ ucfirst($doc->bandeja) }}</a>
@if(session('estado'))<p class="note" role="status">{{ session('estado') }}</p>@endif
@if(session('aviso'))<p class="note warn" role="alert">{{ session('aviso') }}</p>@endif
<section class="card mail-content">
<div class="mail-heading">
<div class="mail-source"><strong>SUNAT</strong> · {{ ucfirst($doc->bandeja) }} <time>{{ $doc->fecha_texto ?: $doc->fecha }}</time></div>
<h1>{{ $doc->asunto }}</h1>
<div>Para <strong>{{ $cliente }}</strong></div>
</div>
@if($detalle)
<div class="mail-text">
@foreach($parrafos as $parrafo)
<p><?php foreach ($parrafo as [$segmento, $idArchivo]):
    if ($idArchivo): ?><a class="mail-download" href="/documentos/{{ $doc->id }}/archivos/{{ $idArchivo }}" download title="Descargar archivo">{{ $segmento }}</a><?php
    else: echo e($segmento);
    endif;
endforeach; ?></p>
@endforeach
@foreach($archivos as $file)
@if($file->origen === 'enlace' && !isset($enlazados[$file->id]))
<p><a class="mail-download" href="/documentos/{{ $doc->id }}/archivos/{{ $file->id }}" download>Descargar {{ $file->nombre }}</a></p>
@endif
@endforeach
</div>
<small>Importado el {{ \Carbon\Carbon::parse($detalle->importado_at,'UTC')->timezone('America/Lima')->format('d/m/Y H:i') }}</small>
@else
<p>Contenido pendiente. Se intentará importar en la próxima sincronización.</p>
@endif
@if($doc->adjunto || count($archivos) || $detalle?->incompleto)
<h2>Adjuntos @if(count($archivos)) · {{ count($archivos) }} @endif</h2>
@foreach($archivos as $file)
<div class="archived">
<div class="mail-file"><b>{{ strtoupper(pathinfo($file->nombre, PATHINFO_EXTENSION)) }}</b>
<div>{{ $file->nombre }}<small>{{ $file->origen === 'enlace' ? 'Enlace del mensaje' : 'Adjunto del correo' }} · {{ number_format($file->bytes/1024,1) }} KB</small></div></div>
<div class="actions">
@if(str_ends_with(strtolower($file->nombre), '.pdf'))
<a href="/documentos/{{ $doc->id }}/archivos/{{ $file->id }}?ver=1" target="_blank" rel="noopener">Ver PDF</a>
@elseif(str_ends_with(strtolower($file->nombre), '.txt'))
<a href="/documentos/{{ $doc->id }}/archivos/{{ $file->id }}?ver=1" target="_blank" rel="noopener">Abrir TXT</a>
@endif
<a href="/documentos/{{ $doc->id }}/archivos/{{ $file->id }}">Descargar</a>
</div></div>
@endforeach
@if($detalle?->incompleto)<p class="note warn">Quedan adjuntos pendientes. La próxima sincronización volverá a intentarlo. Si los necesitas ahora, comprueba el original en SOL.</p>
@elseif(!$archivos->count())<p>Pendiente de importación.</p>@endif
@endif
</section>
@if($importar)
<form method="post" action="/documentos/{{ $doc->id }}/importar" class="import-mail">@csrf
<p>Consultar este correo en SOL puede marcarlo como leído allí. El primer lector registrado en Signum se conserva.</p>
<button class="primary">{{ $detalle && !$detalle->incompleto ? 'Actualizar desde SUNAT' : 'Reintentar ahora' }}</button>
@if(PHP_OS_FAMILY === 'Windows')<button class="assisted" name="asistida" value="1">Con verificación</button>@endif
</form>
@endif
<p>Leído por el equipo @if($primerLector)· primera lectura: {{ $primerLector }} · {{ \Carbon\Carbon::parse($doc->leido_at, 'UTC')->timezone('America/Lima')->format('d/m/Y H:i') }}@endif</p>
<h2>Usuarios que abrieron este correo</h2>
<ul class="mail-readers">
@foreach($lectores as $lector)
<li>{{ $lector->name }} · {{ \Carbon\Carbon::parse($lector->abierto_at, 'UTC')->timezone('America/Lima')->format('d/m/Y H:i') }}</li>
@endforeach
</ul>
</section></body></html>
