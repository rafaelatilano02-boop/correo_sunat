"use strict";
const $ = selector => document.querySelector(selector);
$("#palette").addEventListener("change", async event => {
  const select = event.target;
  const data = new FormData(select.form);
  document.documentElement.dataset.theme = select.value;
  select.disabled = true;
  try {
    const response = await fetch(select.form.action, {method:"POST", body:data});
    $("#theme small").hidden = response.ok;
  } catch {
    $("#theme small").hidden = false;
  } finally {
    select.disabled = false;
  }
});
const normalize = text => text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();

$("#clients").addEventListener("input", event => {
  const query = normalize(event.target.value);
  let found = false;
  for (const client of document.querySelectorAll(".client")) {
    client.hidden = !normalize(client.querySelector(".client-info").textContent).includes(query);
    found ||= !client.hidden;
  }
  $("#no-client").hidden = found || !query;
});

if ($("#query")) {
  const rows = [...document.querySelectorAll("article")];
  const filters = [...document.querySelectorAll("[data-filter]")];
  const search = $("#query");
  const pageSize = 25;
  let filter = "all";
  let page = 0;

  function render() {
    const query = normalize(search.value);
    const visible = rows.filter(row => {
      const text = row.querySelector(".subject").textContent + " " + row.querySelector("time").textContent;
      return (filter === "all" || row.classList.contains(filter)) && normalize(text).includes(query);
    });
    page = Math.max(0, Math.min(page, Math.ceil(visible.length / pageSize) - 1));
    const first = page * pageSize;
    const last = Math.min(first + pageSize, visible.length);
    rows.forEach(row => row.hidden = true);
    visible.slice(first, last).forEach(row => row.hidden = false);
    filters.forEach(btn => btn.setAttribute("aria-pressed", String(btn.dataset.filter === filter)));
    $("#range").textContent = visible.length ? (first + 1) + "–" + last + " de " + visible.length : "0 registros";
    $("#prev").disabled = page === 0;
    $("#next-page").disabled = last === visible.length;
    $("#no-results").hidden = !rows.length || visible.length > 0;
  }
  function select(value) {
    filter = value;
    page = 0;
    render();
  }
  search.oninput = () => select(filter);
  filters.forEach(btn => btn.onclick = () => select(btn.dataset.filter));
  $("#no-results button").onclick = () => { search.value = ""; select("all"); search.focus(); };
  function turn(delta) {
    page += delta;
    render();
    $(".toolbar").scrollIntoView({block:"start"});
  }
  $("#prev").onclick = () => turn(-1);
  $("#next-page").onclick = () => turn(1);
  $("#sync").onsubmit = event => {
    $(".status").textContent = event.submitter?.name === "asistida"
      ? "Completa la verificación en SUNAT. Esperando hasta tres minutos…"
      : "Sincronizando con SUNAT… Mantén el panel abierto.";
    setTimeout(() => document.querySelectorAll("#sync button").forEach(btn => btn.disabled = true), 0);
  };
  for (const form of document.querySelectorAll(".read-form")) {
    form.onsubmit = async event => {
      event.preventDefault();
      const button = form.querySelector("button");
      button.disabled = true;
      try {
        const response = await fetch(form.action, {method:"POST", body:new FormData(form),
          headers:{"Accept":"application/json"}});
        if (!response.ok) throw Error();
        const {pending, client_pending} = await response.json();
        const badge = $(".chosen .client-pending");
        badge.firstChild.textContent = client_pending;
        badge.hidden = client_pending === 0;
        $("nav .active b").textContent = pending;
        $(".pill").textContent = pending + " sin leer";
        form.closest("article").classList.remove("unread");
        const label = document.createElement("span");
        label.className = "read";
        label.append(button.querySelector("svg"), "Leído");
        form.replaceWith(label);
        render();
      } catch {
        button.disabled = false;
        $(".status").textContent = "No se pudo confirmar la lectura. Actualiza la bandeja.";
      }
    };
  }
  render();
}
