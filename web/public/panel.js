const palette = document.querySelector('#palette');
palette.value = localStorage.getItem('signum.theme') || 'Azul';
document.documentElement.dataset.theme = palette.value;
palette.onchange = () => {
    document.documentElement.dataset.theme = palette.value;
    localStorage.setItem('signum.theme', palette.value);
};
const normalize = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim();
document.querySelector('#clients').oninput = event => {
    const query = normalize(event.target.value);
    let found = false;
    for (const client of document.querySelectorAll('.client')) {
        client.hidden = !normalize(client.querySelector('.client-info').textContent).includes(query);
        found ||= !client.hidden;
    }
    document.querySelector('#no-client').hidden = found || !query;
};
for (const button of document.querySelectorAll('[data-filter]')) {
    button.onclick = () => {
        button.form.elements.filtro.value = button.dataset.filter;
        button.form.requestSubmit();
    };
}
const search = document.querySelector('#query');
const tagFilter = document.querySelector('#tag-filter');
if (tagFilter) tagFilter.onchange = () => tagFilter.form.requestSubmit();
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
const sync = document.querySelector('#sync');
if (sync) sync.onsubmit = () => {
    setTimeout(() => {
        sync.querySelectorAll('button').forEach(button => button.disabled = true);
        sync.querySelector('.primary').textContent = 'Sincronizando…';
    }, 0);
};
