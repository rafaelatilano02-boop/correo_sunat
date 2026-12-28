// Una vista restaurada desde el historial conserva los contadores anteriores.
window.addEventListener('pageshow', event => {
    if (event.persisted) location.reload();
});

const palette = document.querySelector('#palette');
palette.value = localStorage.getItem('signum.theme') || 'Azul';
document.documentElement.dataset.theme = palette.value;
palette.onchange = () => {
    document.documentElement.dataset.theme = palette.value;
    localStorage.setItem('signum.theme', palette.value);
};
const normalize = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim();
const clients = document.querySelector('#clients');
if (clients) {
    const rows = [...document.querySelectorAll('#sidebar-client-list .client')];
    const entries = rows.map(row => ({row, text: normalize(row.querySelector('.client-info').textContent)}));
    const selected = rows.findIndex(row => row.classList.contains('chosen'));
    const mobile = matchMedia('(max-width: 760px)');
    const pager = document.querySelector('.client-pages');
    const previous = document.querySelector('#client-prev');
    const next = document.querySelector('#client-next');
    const range = document.querySelector('#client-page');
    const empty = document.querySelector('#no-client');
    const size = 3;
    const selectedPage = () => Math.floor(Math.max(0, selected) / size);
    let page = selectedPage();

    function showClients() {
        const query = normalize(clients.value);
        const matches = entries.filter(({text}) => text.includes(query));
        const last = mobile.matches ? Math.max(0, Math.ceil(matches.length / size) - 1) : 0;
        page = Math.min(last, Math.max(0, page));
        const start = page * size;
        const visibleRows = new Set((mobile.matches ? matches.slice(start, start + size) : matches).map(({row}) => row));
        rows.forEach(row => { row.hidden = !visibleRows.has(row); });
        empty.hidden = matches.length > 0;
        pager.hidden = last === 0;
        previous.disabled = page === 0;
        next.disabled = page === last;
        range.textContent = last ? `${start + 1}–${Math.min(start + size, matches.length)} de ${matches.length}` : '';
    }
    function restartClients() {
        page = normalize(clients.value) ? 0 : selectedPage();
        showClients();
    }
    previous.onclick = () => { page--; showClients(); if (previous.disabled) next.focus(); };
    next.onclick = () => { page++; showClients(); if (next.disabled) previous.focus(); };
    clients.addEventListener('input', restartClients);
    mobile.addEventListener('change', restartClients);
    showClients();
    if (!mobile.matches && selected >= 0 && !rows[selected].hidden) {
        const sidebar = clients.closest('aside');
        const offset = rows[selected].getBoundingClientRect().bottom - sidebar.getBoundingClientRect().bottom;
        if (offset > 0) sidebar.scrollTop += offset + 10;
    }
}
for (const button of document.querySelectorAll('[data-filter]')) {
    button.onclick = () => {
        button.form.elements.filtro.value = button.dataset.filter;
        button.form.requestSubmit();
    };
}
const search = document.querySelector('#query');
const readDialog = document.querySelector('#confirm-read');
if (readDialog) {
    document.querySelector('#mark-all').onclick = () => readDialog.showModal();
    document.querySelector('#cancel-read').onclick = () => readDialog.close();
}
if (search) {
    let timer;
    search.oninput = () => {
        clearTimeout(timer);
        timer = setTimeout(() => search.form.requestSubmit(), 600);
    };
}
const confirmation = document.querySelector('#confirm');
if (confirmation) {
    document.querySelector('#remove').onclick = () => confirmation.showModal();
    document.querySelector('#cancel').onclick = () => confirmation.close();
}
for (const form of document.querySelectorAll('form[data-confirm]')) {
    form.addEventListener('submit', event => {
        if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
}
const syncForms = [...document.querySelectorAll('#sync, .row-sync')];
const sync = syncForms[0];
if (sync) {
    const el = id => document.getElementById(id);
    const modal = el('batch'), all = el('batch-all'), notify = el('sync-notify');
    const choices = [...modal.querySelectorAll('.batch-list input:enabled')];
    const selected = () => choices.filter(c => c.checked);
    let running = false, stop = false;
    function count() {
        const n = selected().length;
        all.checked = n > 0 && n === choices.length;
        all.indeterminate = n > 0 && n < choices.length;
        el('batch-count').textContent = n + ' de ' + choices.length;
        el('batch-start').disabled = !n;
    }
    all.onchange = () => { choices.forEach(c => c.checked = all.checked); count(); };
    choices.forEach(c => c.onchange = count);
    el('batch-search').oninput = e => {
        modal.querySelectorAll('.batch-list label').forEach(label => {
            label.hidden = !normalize(label.textContent).includes(normalize(e.target.value));
        });
    };
    el('sync-many')?.addEventListener('click', () => { count(); modal.showModal(); });
    el('batch-cancel').onclick = () => modal.close();
    el('batch-close').onclick = () => location.reload();
    modal.oncancel = e => {
        if (running) e.preventDefault();
        else if (!el('batch-run').hidden) location.reload();
    };
    el('batch-stop').onclick = () => {
        stop = true;
        el('batch-stop').disabled = true;
        el('batch-stop').textContent = 'Se detendrá al terminar este cliente';
    };
    const supported = 'Notification' in window && window.isSecureContext;
    notify.disabled = !supported;
    notify.checked = supported && Notification.permission === 'granted' && localStorage.getItem('signum.notify') === '1';
    if (!supported) el('notify-state').textContent = 'Solo avisos en el panel';
    notify.onchange = async () => {
        if (notify.checked) {
            try { notify.checked = await Notification.requestPermission() === 'granted'; }
            catch { notify.checked = false; }
        }
        localStorage.setItem('signum.notify', notify.checked ? '1' : '0');
        el('notify-state').textContent = notify.checked ? 'Activado en este navegador' : 'Solo avisos en el panel';
    };
    async function requestClient(client, mode, update) {
        const body = new FormData(sync);
        if (['asistida', 'visor', 'directo'].includes(mode)) body.set(mode,'1');
        const destino = sync.dataset.entidad === 'sunafil' ? sync.action : '/clientes/' + client.value + '/sincronizar';
        const response = await fetch(destino, {
            method:'POST', body, headers:{Accept:'application/x-ndjson'}
        });
        if (response.status === 404) return {codigo:2, mensaje:'Cliente no disponible'};
        if (!response.ok || !response.headers.get('content-type')?.includes('application/x-ndjson')) throw Error();
        const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
        let buffer = '';
        while (true) {
            const {done,value} = await reader.read();
            if (done) throw Error();
            const lines = (buffer + value).split('\n');
            buffer = lines.pop();
            for (const line of lines) {
                if (!line.trim()) continue;
                const event = JSON.parse(line);
                if ('codigo' in event) return event;
                update(event);
            }
        }
    }
    async function run(list, mode) {
        if (running || !list.length) return;
        running = true;
        el('batch-pick').hidden = true;
        el('batch-run').hidden = false;
        el('batch-title').textContent = 'Sincronizando…';
        el('batch-visor').hidden = mode !== 'visor' || sync.dataset.entidad === 'sunafil';
        el('batch-overall').hidden = el('batch-stop').hidden = list.length === 1;
        if (!modal.open) modal.showModal();
        const bar = el('batch-progress'), phase = el('batch-phase');
        const start = Date.now();
        let last = start, processed = 0, ok = 0, newDocs = 0;
        const updateTotal = () => {
            el('batch-total').max = list.length;
            el('batch-total').value = processed;
            el('batch-summary').textContent = processed+' de '+list.length+' clientes procesados · '+Math.floor(processed*100/list.length)+'%';
        };
        const tick = () => {
            const idle = Math.floor((Date.now()-last)/1000);
            el('batch-time').textContent = Math.floor((Date.now()-start)/1000)+' s transcurridos · Mantén esta pestaña abierta';
            el('batch-wait').hidden = idle < 60;
            el('batch-wait').textContent = idle+' s sin avance confirmado. Puede estar esperando a SUNAT, una descarga o tu verificación.';
        };
        function update({etapa, hechos, total}) {
            last = Date.now();
            tick();
            const labels = {iniciando:'Preparando la revisión',acceso:sync.dataset.entidad === 'sunafil' ? 'Ingresando a SUNAFIL' : (mode === 'asistida'?'Completa la verificación en SOL':'Ingresando a SOL'),
                guardando:'Guardando resultados',notificaciones:'Notificaciones',mensajes:'Mensajes'};
            phase.textContent = labels[etapa];
            bar.removeAttribute('value');
            if (total && hechos <= total) {
                bar.max = total;
                bar.value = hechos;
                phase.textContent += ' · '+hechos+' de '+total+' revisados · '+Math.floor(100*hechos/total)+'%';
            } else if (hechos) phase.textContent += ' · '+hechos+' revisados';
        }
        const timer = setInterval(tick,1000);
        updateTotal();
        for (const c of list) {
            if (stop) break;
            el('batch-name').textContent = c.dataset.name;
            update({etapa:'iniciando'});
            let result;
            try { result = await requestClient(c, mode, update); }
            catch {
                stop = true;
                result = {codigo:-1,mensaje:'Sin confirmación. Revisa tu sesión y la última revisión antes de reintentar.'};
            }
            processed++;
            if (result.codigo === 0) ok++;
            newDocs += Number(result.nuevas || 0);
            const li = document.createElement('li');
            li.dataset.ok = result.codigo === 0;
            li.textContent = c.dataset.name+' · '+(result.estado === 'parcial' ? 'Parcial' : result.mensaje)
                + (result.nuevas != null ? ' · '+result.nuevas+' nuevos' : '');
            el('batch-results').append(li);
            el('batch-results').scrollTop = el('batch-results').scrollHeight;
            updateTotal();
        }
        clearInterval(timer);
        running = false;
        const title = processed < list.length ? 'Sincronización detenida' : ok === processed ? 'Sincronización completada' : 'Sincronización con incidencias';
        const summary = ok+' correctos · '+(processed-ok)+' con incidencias · '+(list.length-processed)+' pendientes · '+newDocs+' documentos nuevos';
        el('batch-title').textContent = title;
        phase.textContent = summary;
        el('batch-time').textContent = 'Tiempo total · '+Math.floor((Date.now()-start)/1000)+' s';
        bar.hidden = el('batch-name').hidden = el('batch-wait').hidden = el('batch-stop').hidden = true;
        el('batch-close').hidden = false;
        el('batch-close').focus();
        document.title = title+' · Signum SOL';
        if (notify.checked && supported && Notification.permission === 'granted') {
            try { new Notification(title, {body:summary}); }
            catch { el('batch-time').textContent += ' · Aviso del navegador no disponible'; }
        }
    }
    el('batch-start').onclick = () => run(selected());
    for (const form of syncForms) {
        form.onsubmit = e => {
            e.preventDefault();
            run(choices.filter(c => c.value === form.dataset.current), e.submitter?.name);
        };
    }
}
