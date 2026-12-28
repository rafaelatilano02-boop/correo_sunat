<!doctype html>
<html lang="es" data-theme="Azul">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Signum SOL · {{ request()->routeIs('clientes.editar') ? 'Editar cliente' : ($alta?'Registro':($bandeja === 'sunafil' ? 'SUNAFIL' : ucfirst($bandeja))) }}</title>
<link rel="stylesheet" href="/panel.css?v=tabla-sunafil">
<script src="/panel.js?v=acceso-directo" defer></script>
</head>
<body>
@include('simbolos')
<aside>
<div class="brand"><span><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#mail"/></svg></span>Signum SOL</div>
<nav class="global-nav" aria-label="Navegación principal"><a href="/panel">Resumen</a><a href="/todos">Todos los correos</a><a href="/clientes">Directorio</a>@unless($cliente)<a href="{{ route('sunafil') }}">SUNAFIL</a>@endunless @if(auth()->user()->admin)<a href="{{ route('automatizacion') }}">Automatización</a>@endif</nav>
@if($cliente)
<div class="section-title">Bandejas</div>
<nav aria-label="Bandejas">
@foreach(['notificaciones','mensajes'] as $tipo)
<a class="{{ !$config && !$alta && $tipo===$bandeja?'active':'' }}" href="/?cliente={{ $cliente->id }}&bandeja={{ $tipo }}">
@if($loop->first) <svg viewBox="0 0 24 24" aria-hidden="true"><use href="#inbox"/></svg> @else <svg viewBox="0 0 24 24" aria-hidden="true"><use href="#mail"/></svg> @endif
{{ ucfirst($tipo) }}<b>{{ $totales[$tipo]??0 }}</b></a>
@endforeach
<a href="{{ route('sunafil', ['cliente'=>$cliente->id]) }}" @if($bandeja === 'sunafil') class="active" aria-current="page" @endif><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#inbox"/></svg> SUNAFIL</a>
</nav>
@endif
<div class="sidebar-clients">
<div class="sidebar-heading"><h2 class="section-title">Clientes</h2><span>{{ count($clientes) }}</span></div>
@if($clientes->isNotEmpty())
<label class="search"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#search"/></svg><input type="search" placeholder="Nombre o RUC" aria-label="Buscar cliente" id="clients"></label>
<div class="clients" id="sidebar-client-list">
@foreach($clientes as $c)
<a class="client {{ !$config && !$alta && $cliente?->id===$c->id?'chosen':'' }}" @if(!$config && !$alta && $cliente?->id===$c->id) aria-current="true" @endif href="{{ $bandeja === 'sunafil' ? route('sunafil', ['cliente'=>$c->id]) : '/?cliente='.$c->id.'&bandeja='.$bandeja }}">
<span class="avatar">{{ mb_strtoupper(mb_substr($c->nombre,0,2)) }}</span>
<span class="client-info"><strong title="{{ $c->nombre }}">{{ $c->nombre }}</strong><small>{{ $c->ruc }}</small></span>
@if($c->pendientes)<b class="client-pending" title="Sin leer en ambas bandejas">{{ $c->pendientes }}</b>@endif
</a>
@endforeach
<small id="no-client" hidden>Sin clientes coincidentes</small>
</div>
<div class="client-pages" hidden>
    <button type="button" id="client-prev" aria-label="Página anterior de clientes" aria-controls="sidebar-client-list"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#next"/></svg></button>
    <span id="client-page" aria-live="polite"></span>
    <button type="button" id="client-next" aria-label="Página siguiente de clientes" aria-controls="sidebar-client-list"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#next"/></svg></button>
</div>
@endif
</div>
@if(auth()->user()->admin)
<a class="add" href="{{ route('clientes.nuevo', ['cliente'=>$cliente?->id,'bandeja'=>$bandeja === 'sunafil' ? 'notificaciones' : $bandeja]) }}"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#plus"/></svg> Registrar cliente</a>
<a class="add settings" href="/configuracion">Configuración</a>
@endif
<div id="theme"><label for="palette">Tema</label>
<select id="palette">@foreach(['Azul','Esmeralda','Violeta','Terracota','Nocturno'] as $tema)<option>{{ $tema }}</option>@endforeach</select></div>
<footer><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#shield"/></svg> {{ auth()->user()->name }} <form action="/salir" method="post">@csrf<button>Salir</button></form></footer>
</aside>
<main>
@if($config)
<section class="workspace settings-page">
<h1>Configuración</h1>
<p>Administración del estudio · {{ auth()->user()->name }}</p>
@if(session('estado'))<p class="note" role="status">{{ session('estado') }}</p>@endif
<h2>Sincronización diaria</h2>
@if(!$horarioDisponible)
<p class="note warn">Cierra y vuelve a iniciar Signum Web para aplicar la actualización de la base.</p>
@else
<p>Los horarios usan la hora de Perú y requieren el programador del VPS.</p>
@foreach(['SUNAT'=>$horarioDiario, 'SUNAFIL'=>$horarioSunafil] as $entidad => $horario)
@php
    $erroresHorario = $errors->getBag($entidad === 'SUNAFIL' ? 'sunafil' : 'default');
@endphp
<form method="post" action="{{ route('horario.guardar', $entidad === 'SUNAFIL' ? ['entidad'=>$entidad] : []) }}" class="card settings-card">@csrf
<h3>{{ $entidad }}</h3>
@if($erroresHorario->any())<p class="note warn" role="alert">{{ $erroresHorario->first() }}</p>@endif
<div class="settings-fields">
<label class="schedule-toggle"><input type="checkbox" name="activo" value="1" @checked($erroresHorario->any() ? old('activo') : $horario !== null)> Activar sincronización diaria de {{ $entidad }}</label>
<label class="schedule-time">Hora de inicio <input type="time" name="hora" required value="{{ $erroresHorario->any() ? old('hora') : ($horario->hora ?? '23:00') }}"></label>
</div>
@if($entidad === 'SUNAFIL')
<p>Consulta el resumen de los clientes activos con SUNAFIL habilitado y credenciales SOL registradas.</p>
@if(!config('signum.sunafil'))<p class="note warn">La consulta de SUNAFIL está desactivada en este entorno.</p>@endif
@else
<p>El horario común sustituye las frecuencias por cliente mientras esté activo.</p>
@endif
<button class="primary">Guardar horario de {{ $entidad }}</button>
</form>
@endforeach
@endif
<h2>Trabajadores</h2>
<p>Desactivar bloquea las sesiones abiertas. Al reactivar, el trabajador deberá iniciar sesión de nuevo y recuperará las asignaciones que conserve.</p>
<div class="card">
@forelse($trabajadores as $t)
<div class="team-row">
<div class="archived"><div><strong>{{ $t->name }}</strong><small>{{ $t->email }} · {{ $t->activo ? 'Activo' : 'Inactivo' }}</small></div>
<div class="actions">
<form method="post" action="/trabajadores/{{ $t->id }}">@csrf @method('PATCH')
<button class="assisted" name="activo" value="{{ $t->activo ? 0 : 1 }}">{{ $t->activo ? 'Desactivar' : 'Reactivar' }}</button>
</form>
<form method="post" action="/trabajadores/{{ $t->id }}" data-confirm="¿Eliminar el acceso y las asignaciones de este trabajador? Se conservará su historial de lecturas.">@csrf @method('DELETE')
<button class="danger">Eliminar</button>
</form></div></div>
@php
    $erroresEdicion = $errors->getBag('trabajador'.$t->id);
@endphp
<details class="team-edit" @if($erroresEdicion->any()) open @endif>
<summary>Editar credenciales</summary>
<form method="post" action="/trabajadores/{{ $t->id }}/credenciales" class="credential-form">@csrf @method('PATCH')
@if($erroresEdicion->any())<p class="note warn" role="alert">{{ $erroresEdicion->first() }}</p>@endif
<label>Nombre<input name="name" required maxlength="150" value="{{ $erroresEdicion->any() ? old('name') : $t->name }}"></label>
<label>Correo de acceso<input type="email" name="email" required maxlength="255" value="{{ $erroresEdicion->any() ? old('email') : $t->email }}"></label>
<label>Nueva contraseña (opcional)<input type="password" name="password" autocomplete="new-password" minlength="12" maxlength="72"></label>
<label>Confirmar nueva contraseña<input type="password" name="password_confirmation" autocomplete="new-password" minlength="12" maxlength="72"></label>
<div class="actions"><button class="primary">Guardar cambios</button></div>
</form></details></div>
@empty<p class="settings-empty">Aún no hay trabajadores.</p>@endforelse
</div>
<details class="registration" @if($errors->any()) open @endif>
<summary>Registrar trabajador</summary>
<form method="post" action="/trabajadores" class="card">@csrf
@if($errors->any())<p class="note warn" role="alert">{{ $errors->first() }}</p>@endif
<label>Nombre<input required name="name" maxlength="150" value="{{ old('name') }}"></label>
<label>Correo de acceso<input required type="email" name="email" maxlength="255" value="{{ old('email') }}"></label>
<label>Contraseña del panel (mínimo 12 caracteres)<input required type="password" name="password" autocomplete="new-password" minlength="12" maxlength="72"></label>
<label>Confirmar contraseña<input required type="password" name="password_confirmation" autocomplete="new-password" minlength="12" maxlength="72"></label>
<button class="primary">Crear trabajador</button>
</form></details>
<h2>Clientes archivados</h2>
<p>Al restaurar un cliente, sus trabajadores asignados recuperan el acceso.</p>
<div class="card">
@forelse($archivados as $c)
<div class="archived"><div><strong>{{ $c->nombre }}</strong><small>RUC {{ $c->ruc }}</small></div>
<form method="post" action="/clientes/{{ $c->id }}/restaurar">@csrf<button class="primary">Restaurar</button></form></div>
@empty<p class="settings-empty">No hay clientes archivados.</p>@endforelse
</div>
<h2>Actividad de clientes</h2>
<div class="card">
@forelse($historial as $evento)
<div class="archived"><div><strong>{{ $evento->nombre }} · {{ $evento->campos }}</strong>
<small>{{ $evento->name }} · {{ \Carbon\Carbon::parse($evento->fecha)->timezone('America/Lima')->format('d/m/Y H:i') }}</small></div></div>
@empty<p class="settings-empty">Aún no hay actividad registrada.</p>@endforelse
</div><p><a href="/">Volver al buzón</a></p>
</section>
@elseif($alta)
<section class="registration">
@if(request()->routeIs('clientes.editar'))
<div class="eyebrow">Clientes / RUC {{ $cliente->ruc }}</div>
<h1>Editar cliente</h1>
@if(session('estado'))<p class="note" role="status">{{ session('estado') }}</p>@endif
<form class="card" method="post" action="/clientes/{{ $cliente->id }}" autocomplete="off">
@csrf @method('PATCH')
@if($errors->any())<p role="alert" class="note warn">{{ $errors->first() }}</p>@endif
<label>Razón social<input required name="nombre" maxlength="200" value="{{ old('nombre', $cliente->nombre) }}"></label>
@include('frecuencia', ['intervalo'=>$cliente->intervalo_minutos])
<strong>Trabajadores con acceso</strong>
<p>Selecciona el equipo completo. Si dejas todas las casillas vacías se mantienen los accesos actuales.</p>
@foreach($trabajadores as $t)
<label class="assignment"><input type="checkbox" name="equipo[]" value="{{ $t->id }}" @checked(in_array($t->id, (array)old('equipo', old('retirar') ? [] : $cliente->equipo)))>{{ $t->name }}</label>
@endforeach
@if($cliente->equipo)
<label class="assignment"><input type="checkbox" name="retirar" value="1" @checked(old('retirar'))>Retirar todos los accesos de trabajadores</label>
@endif
<strong>Credenciales SOL</strong>
<p>Usuario SOL · {{ $cliente->usuario_sol_registrado ? 'Registrado' : 'Sin registrar' }}<br>
Clave SOL · {{ $cliente->clave_sol_registrada ? 'Registrada' : 'Sin registrar' }}</p>
@if($sunat)
<p>Deja ambos campos vacíos para conservar las actuales. Guardar no inicia sesión en SUNAT.</p>
<label>Usuario SOL<input name="usuario" maxlength="60" autocomplete="off"></label>
<label>Nueva clave SOL<input name="password" type="password" maxlength="256" autocomplete="new-password"></label>
@endif
<div class="actions"><button class="primary">Guardar cambios</button><a href="/?cliente={{ $cliente->id }}">Cancelar</a></div>
</form>
<h2>Casilla SUNAFIL</h2>
<form class="card" method="post" action="/sunafil/{{ $cliente->id }}">
    @csrf @method('PATCH')
    <p>Consulta SUNAFIL {{ $cliente->sunafil_habilitado ? 'habilitada' : 'deshabilitada' }} para este cliente.</p>
    <div class="actions">
        <button class="assisted" name="habilitado" value="{{ $cliente->sunafil_habilitado ? 0 : 1 }}">{{ $cliente->sunafil_habilitado ? 'Deshabilitar SUNAFIL' : 'Habilitar SUNAFIL' }}</button>
        <a href="{{ route('sunafil', ['cliente'=>$cliente->id]) }}">Abrir SUNAFIL</a>
    </div>
</form>
@if($cliente->cambios->isNotEmpty())
<h2>Últimos cambios</h2>
@foreach($cliente->cambios as $c)
<p>{{ \Carbon\Carbon::parse($c->fecha)->timezone('America/Lima')->format('d/m/Y H:i') }} · {{ $c->name }} · {{ $c->campos }}</p>
@endforeach
@endif
@else
<div class="eyebrow">Clientes / Alta</div>
<h1>Registrar cliente</h1><p>Registra el cliente en el buzón del estudio.</p>
<form class="card" method="post" action="/clientes" autocomplete="off">@csrf
@if($errors->any())<p role="alert" class="note warn">{{ $errors->first() }}</p>@endif
<label>RUC<input name="ruc" required pattern="[0-9]{11}" maxlength="11" inputmode="numeric" placeholder="11 dígitos" value="{{ old('ruc') }}"></label>
<label>Razón social (opcional)<input name="nombre" maxlength="200" value="{{ old('nombre') }}"></label>
@include('frecuencia', ['intervalo'=>0])
<label>Asignar a un trabajador (opcional)
<select name="trabajador"><option value="">Solo administradores</option>
@foreach($trabajadores as $t)
<option value="{{ $t->id }}" @selected(old('trabajador')==$t->id)>{{ $t->name }}</option>
@endforeach
</select></label>
@if($sunat)
<label>Usuario SOL<input name="usuario" required maxlength="60" autocomplete="off"></label>
<label>Clave SOL<input name="password" type="password" required maxlength="256" autocomplete="new-password"></label>
<p>La clave se guarda cifrada. Guardar el cliente no inicia sesión en SUNAT.</p>
@else
<p>Entorno de prueba sin conexión a SUNAT. Usa datos ficticios.</p>
@endif
<div class="actions"><button class="primary">Guardar cliente</button><a href="{{ $cliente?'/?cliente='.$cliente->id.'&bandeja='.$bandeja:'/' }}">Cancelar</a></div>
</form>
@endif
</section>
@elseif($bandeja === 'sunafil')
@include('sunafil')
@elseif($cliente)
<header><div class="account"><span class="avatar">{{ mb_strtoupper(mb_substr($cliente->nombre,0,2)) }}</span>
<div><strong>{{ $cliente->nombre }}</strong><small>RUC {{ $cliente->ruc }}</small></div></div>
@if(auth()->user()->admin)
<div class="actions">
@if($sunat)
<form class="actions" id="sync" data-current="{{ $cliente->id }}" method="post" action="/clientes/{{ $cliente->id }}/sincronizar">@csrf
@if(PHP_OS_FAMILY === 'Windows')<button class="assisted" name="asistida" value="1" @disabled(!$cliente->sincronizable)>Con verificación</button>@endif
<button class="primary" @disabled(!$cliente->sincronizable)>Sincronizar</button>
<button class="assisted" name="directo" value="1" @disabled(!$cliente->sincronizable)>Probar acceso directo</button>
@if(\App\Http\Controllers\SunatController::visorDisponible())
<button class="assisted" name="visor" value="1" @disabled(!$cliente->sincronizable)>Sincronizar con visor</button>
@endif
<button type="button" class="assisted" id="sync-many">Sincronizar todos</button>
</form>
@include('sincronizacion')
@endif
<a href="{{ route('clientes.editar', ['cliente'=>$cliente->id]) }}">Editar cliente</a>
<button class="danger" id="remove" type="button">Eliminar cliente</button>
</div>
<dialog id="confirm" aria-labelledby="confirm-title">
<h2 id="confirm-title">¿Eliminar cliente?</h2>
<strong>{{ $cliente->nombre }} · {{ $cliente->ruc }}</strong>
<p>Se quitará de las bandejas de todo el equipo. Los documentos y lecturas se conservarán. Puedes restaurarlo en Configuración.</p>
<form class="actions" method="post" action="/clientes/{{ $cliente->id }}">@csrf @method('DELETE')
<button type="button" id="cancel" autofocus>Cancelar</button><button class="danger">Confirmar eliminación</button></form>
</dialog>
@endif
</header>
<div class="workspace">
@if(session('estado'))<p class="note" role="status">{{ session('estado') }}</p>@endif
@if(session('aviso'))<p class="note warn" role="alert">{{ session('aviso') }}</p>@endif
@if($sunat)
<p class="status">Sincronizar importa los mensajes y adjuntos pendientes. SUNAT puede marcar como leído cada correo que se abra. La lectura del equipo es independiente.</p>
@if(auth()->user()->admin)
<label class="notify-option"><input type="checkbox" id="sync-notify"> Avisarme al terminar la sincronización <small id="notify-state"></small></label>
@endif
@if($revision)
<p class="note {{ $revision->estado==='ok'?'':'warn' }}">Última revisión · {{ \Carbon\Carbon::parse($revision->fecha, 'UTC')->timezone('America/Lima')->format('d/m/Y H:i') }} · <strong>{{ match($revision->origen ?? null) {'automatica'=>'Automática','manual'=>'Manual',default=>'Origen no registrado'} }}</strong> · {{ $revision->estado }} · {{ $revision->nuevas }} nuevos @if($revision->motivo) · {{ $revision->motivo }} @endif</p>
@php
$explicacion = match ($revision->motivo) {
    'formulario_sol_incompleto' => 'El formulario de SUNAT no terminó de cargar. Signum no envió la clave.',
    'retorno_sol_incompleto' => 'SUNAT quedó en la bienvenida y Signum no pudo recuperar el menú en la misma sesión.',
    'sesion_sol_no_iniciada' => 'Volvió a aparecer el formulario de SUNAT. Signum no volvió a enviar la clave.',
    'verificacion_pendiente' => 'Se agotó la espera de la revisión asistida sin detectar el menú ni el buzón.',
    'menu_buzon_no_abierto' => 'Signum encontró «Buzón Electrónico», pero no pudo abrirlo.',
    'listado_no_confirmado:seguridad' => 'Al terminar la espera todavía se detectaba una pantalla de seguridad de SUNAT.',
    'listado_no_confirmado:seguridad_marco' => 'Se detectó seguridad de SUNAT en un marco secundario.',
    'listado_no_confirmado:seguridad_reset' => 'Durante el acceso se interrumpió una conexión con SUNAT.',
    'listado_no_confirmado:seguridad_http_4xx' => 'Durante el acceso SUNAT respondió con un error HTTP 4xx.',
    'listado_no_confirmado:seguridad_http_5xx' => 'Durante el acceso SUNAT respondió con un error HTTP 5xx.',
    'listado_no_confirmado:seguridad_tras_opcion' => 'El acceso no avanzó al buzón después de elegir la opción ofrecida por SUNAT.',
    default => str_contains($revision->motivo ?? '', 'mensajes:pagina_sol_vacia')
        ? 'La página de Mensajes quedó vacía después de avanzar. Se conservó lo que Signum pudo guardar.'
        : null,
};
@endphp
@if($explicacion)
<p class="note warn">{{ $explicacion }} No se pudo comprobar si hay correos nuevos. Evita repetir el acceso hasta revisar la incidencia.</p>
@endif
@else<p class="status">Sin revisiones todavía</p>@endif
@endif
<div class="title"><h1>{{ ucfirst($bandeja) }}</h1><span class="pill">{{ $totales[$bandeja]??0 }} sin leer</span>
<button type="button" class="assisted" id="mark-all" @disabled(empty($totales[$bandeja]))>Marcar todos como leídos</button></div>
<dialog id="confirm-read" aria-labelledby="read-heading">
<h2 id="read-heading">¿Marcar todos como leídos?</h2>
<strong>{{ $cliente->nombre }} · {{ ucfirst($bandeja) }}</strong>
<p>Se marcarán los {{ $totales[$bandeja]??0 }} documentos pendientes de esta bandeja para todo el equipo, incluidas las demás páginas y los que no coinciden con los filtros. La lectura en SUNAT no cambia.</p>
<form class="actions" action="/clientes/{{ $cliente->id }}/leer-todos" method="post">@csrf
<input type="hidden" name="bandeja" value="{{ $bandeja }}">
<input type="hidden" name="hasta" value="{{ $hasta }}">
<button type="button" id="cancel-read" autofocus>Cancelar</button><button class="primary">Confirmar lectura</button>
</form></dialog>
<p class="status">Lectura compartida con el equipo asignado</p>
<section class="card mailbox">
<form class="toolbar" action="/">
<input type="hidden" name="cliente" value="{{ $cliente->id }}">
<input type="hidden" name="bandeja" value="{{ $bandeja }}">
<input type="hidden" name="filtro" value="{{ request('filtro','todos') }}">
<label class="search"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#search"/></svg><input type="search" id="query" name="q" maxlength="150" aria-label="Buscar en la bandeja" placeholder="Buscar por asunto o fecha" value="{{ request('q') }}"></label>
<input type="hidden" name="etiqueta" value="{{ request('etiqueta') }}">
<div class="filters">
@foreach(['todos'=>'Todos','pendientes'=>'Sin leer','adjuntos'=>'Con adjunto'] as $k=>$v)
<button type="button" data-filter="{{ $k }}" aria-pressed="{{ request('filtro','todos')===$k?'true':'false' }}">@if($k==='adjuntos') <svg viewBox="0 0 24 24" aria-hidden="true"><use href="#clip"/></svg> @endif {{ $v }}</button>
@endforeach
</div>
<div class="tag-strip" role="group" aria-label="Filtrar por etiqueta">
<a href="{{ request()->fullUrlWithQuery(['cliente'=>$cliente->id,'etiqueta'=>null,'page'=>1]) }}"
   @if(!request()->filled('etiqueta')) aria-current="true" @endif>Todas las etiquetas</a>
@foreach($etiquetas as $tag)
<a href="{{ request()->fullUrlWithQuery(['cliente'=>$cliente->id,'etiqueta'=>$tag->nombre,'page'=>1]) }}"
   style="--fondo:{{ $tag->color }};--texto:{{ $tag->texto }}"
   @if(request('etiqueta')===$tag->nombre) aria-current="true" @endif>{{ $tag->nombre }}</a>
@endforeach
</div></form>
<div class="head"><span>Asunto</span><span>Fecha</span><span>Lectura</span></div>
@if($totalContenidoPendiente)
<p class="content-pending-summary" role="status">{{ $totalContenidoPendiente }} correos con contenido pendiente. Los indicadores numerados señalan cuáles.</p>
@endif
@forelse($filas as $fila)
<article class="{{ $fila->leido_at?'':'unread' }}">
<div class="subject"><i></i><div class="subject-body"><div class="subject-line">@if($fila->entidad==='SUNAT')<a class="open-mail" href="/documentos/{{ $fila->id }}">{{ $fila->asunto }}</a>@else{{ $fila->asunto }}@endif
@if($fila->contenido_pendiente_numero)<span class="detail-pending" title="Contenido pendiente número {{ $fila->contenido_pendiente_numero }}">{{ $fila->contenido_pendiente_numero }}</span>@endif
</div>
@if(isset($porDocumento[$fila->id]))
<div class="tags">
@foreach($porDocumento[$fila->id] as $tag)
<a class="tag" style="--tag:{{ preg_match('/^#[a-fA-F0-9]{6}$/D', $tag->color) ? $tag->color : '#64748b' }}"
   href="{{ request()->fullUrlWithQuery(['cliente'=>$cliente->id,'etiqueta'=>$tag->nombre,'page'=>1]) }}">{{ $tag->nombre }}</a>
@endforeach
</div>
@endif
</div>@if($fila->adjunto)<span title="Con adjunto"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#clip"/></svg></span>@endif</div>
<time>{{ $fila->fecha_texto ?: ($fila->fecha ? date('d/m/Y',strtotime($fila->fecha)) : 'Sin fecha') }}</time>
@if($fila->leido_at)
<span class="read"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#check"/></svg> <span>Leído por {{ $fila->lector }}<small>{{ \Carbon\Carbon::parse($fila->leido_at)->timezone('America/Lima')->format('d/m/Y H:i') }}</small></span></span>
@else
<form class="read-form" method="post" action="/leer/{{ $fila->id }}">@csrf<button><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#check"/></svg> Marcar leído</button></form>
@endif
</article>
@empty
<div class="empty"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#inbox"/></svg>
@if(request('q') || request('filtro','todos')!=='todos' || request()->filled('etiqueta'))
<strong>Sin coincidencias</strong><a href="/?cliente={{ $cliente->id }}&bandeja={{ $bandeja }}">Limpiar filtros</a>
@else<strong>Sin registros importados</strong>@endif
</div>
@endforelse
<div class="pager"><span>{{ $filas->firstItem()??0 }}–{{ $filas->lastItem()??0 }} de {{ $filas->total() }}</span>
<a id="prev" aria-label="Página anterior" @if($filas->previousPageUrl()) href="{{ $filas->previousPageUrl() }}" @endif><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#next"/></svg></a>
<a aria-label="Página siguiente" @if($filas->nextPageUrl()) href="{{ $filas->nextPageUrl() }}" @endif><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#next"/></svg></a></div>
</section></div>
@else
<div class="empty">Sin clientes asignados</div>
@endif
</main></body></html>
