<dialog id="batch" aria-labelledby="batch-title">
<h2 id="batch-title">Sincronizar clientes</h2>
<section id="batch-pick">
<p>Elige todos o solo algunos. SOL puede marcar los correos como leídos. La lectura del equipo se conserva.</p>
<input type="search" id="batch-search" placeholder="Buscar por nombre o RUC" aria-label="Buscar clientes para sincronizar">
<label><input type="checkbox" id="batch-all" checked> Todos los disponibles <strong id="batch-count"></strong></label>
<div class="batch-list">
@foreach($clientes as $c)
<label><input type="checkbox" value="{{ $c->id }}" data-name="{{ $c->nombre }}" @checked($c->sincronizable) @disabled(!$c->sincronizable)>
<span>{{ $c->nombre }}<small>{{ $c->ruc }} @if(!$c->sincronizable) · Sin credenciales SOL @endif</small></span></label>
@endforeach
</div>
<p>La búsqueda solo filtra la lista. Se procesarán todos los marcados, uno por uno.</p>
<div class="actions"><button type="button" class="assisted" id="batch-cancel">Cancelar</button>
<button type="button" class="primary" id="batch-start">Iniciar sincronización</button></div>
</section>
<section id="batch-run" hidden>
<div id="batch-overall" hidden>
<strong id="batch-summary"></strong>
<progress id="batch-total" aria-label="Clientes procesados"></progress>
</div>
<h3 id="batch-name"></h3>
<div id="batch-phase" role="status"></div>
<progress id="batch-progress" aria-label="Avance de la bandeja"></progress>
<p id="batch-time"></p>
<p id="batch-wait" class="note warn" hidden></p>
<ol id="batch-results"></ol>
<div class="actions">
<a id="batch-visor" href="http://127.0.0.1:6080/vnc.html?autoconnect=true" target="_blank" rel="noopener noreferrer" hidden>Abrir visor noVNC</a>
<button id="batch-stop" type="button" class="assisted">Detener después de este cliente</button>
<button id="batch-close" type="button" class="primary" hidden>Actualizar buzón</button>
</div>
</section>
</dialog>
