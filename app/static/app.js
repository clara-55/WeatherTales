// WeatherTales demo web. Plain JS, no build step: it only calls our own API (same origin).

const PLACES = [
  // The first three are refreshed by the weather ETL, so they should be cache hits
  { name: "Lleida", lat: 41.617, lon: 0.62 },
  { name: "Barcelona", lat: 41.39, lon: 2.17 },
  { name: "Madrid", lat: 40.42, lon: -3.7 },
  { name: "Londres", lat: 51.51, lon: -0.13 },
  { name: "Oslo", lat: 59.91, lon: 10.75 },
  { name: "Reykjavík", lat: 64.15, lon: -21.94 },
  { name: "Tòquio", lat: 35.68, lon: 139.69 },
];

// Same values as the Genre enum in app/core/genres.py
const GENRES = {
  aventura: "Aventura", fantasia: "Fantasia", ciencia_ficcio: "Ciència-ficció",
  misteri: "Misteri", terror: "Terror", romantic: "Romàntic", comedia: "Comèdia",
  drama: "Drama", historic: "Històric", familiar: "Familiar",
};

const MOODS = {
  energic: "Energètic", reflexiu: "Reflexiu", intrigant: "Intrigant",
  acollidor: "Acollidor", magic: "Màgic", intens: "Intens",
};

const SOURCES = {
  "open-meteo": "Temps (Open-Meteo)",
  "tmdb": "Pel·lícules (TMDB)",
  "open-library": "Llibres (Open Library)",
};

const CACHE_TEXT = {
  hit: "de la cache (Mongo)",
  miss: "acabat de demanar a Open-Meteo",
  stale: "còpia antiga: Open-Meteo no respon",
};

// Open-Meteo WMO weather codes -> icon and text
function describeWeather(code) {
  if (code === 0) return ["☀️", "Cel serè"];
  if (code <= 2) return ["🌤️", "Poc ennuvolat"];
  if (code === 3) return ["☁️", "Cobert"];
  if (code === 45 || code === 48) return ["🌫️", "Boira"];
  if (code >= 51 && code <= 57) return ["🌦️", "Plugim"];
  if ((code >= 61 && code <= 67) || (code >= 80 && code <= 82)) return ["🌧️", "Pluja"];
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return ["❄️", "Neu"];
  if (code >= 95) return ["⛈️", "Tempesta"];
  return ["🌡️", `Codi ${code}`];
}

const state = { lat: null, lon: null, type: "all", genre: "", limit: 5, simulate: "", request: 0 };
const $ = (id) => document.getElementById(id);

// ---------- Helpers ----------

/** Escape text from the API before putting it into HTML. */
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[c]);
}

/** Mongo may give datetimes without a time zone: they are UTC, so add the Z. */
function parseDate(value) {
  if (!value) return null;
  return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(value) ? value : value + "Z");
}

function ago(value) {
  const date = parseDate(value);
  if (!date) return "mai";
  const minutes = Math.round((Date.now() - date) / 60000);
  if (minutes < 1) return "ara mateix";
  if (minutes < 60) return `fa ${minutes} min`;
  const hours = Math.round(minutes / 60);
  return hours < 48 ? `fa ${hours} h` : `fa ${Math.round(hours / 24)} dies`;
}

/** fetch() that also writes every request in the "Peticions" panel. */
async function api(method, url) {
  const start = performance.now();
  let response;
  try {
    response = await fetch(url, { method });
  } catch (error) {
    logRequest(method, url, "ERR", performance.now() - start);
    throw error;
  }
  logRequest(method, url, response.status, performance.now() - start);
  const body = await response.json().catch(() => ({}));
  if (!response.ok && response.status !== 503) {
    throw new Error(body.detail ? JSON.stringify(body.detail) : `HTTP ${response.status}`);
  }
  return { status: response.status, body };
}

function logRequest(method, url, status, ms) {
  const item = document.createElement("li");
  const ok = typeof status === "number" && status < 400;
  item.innerHTML = `<span class="m">${method}</span><span class="s ${ok ? "ok" : "bad"}">${status}</span>`
    + `<span class="u" title="${esc(url)}">${esc(url)}</span><span>${Math.round(ms)} ms</span>`;
  $("log").prepend(item);
  while ($("log").children.length > 40) $("log").lastChild.remove();
}

// ---------- 1. Place ----------

function renderPlaces() {
  $("places").innerHTML = PLACES.map((p, i) => `<button data-i="${i}">${esc(p.name)}</button>`).join("");
  $("places").addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    const place = PLACES[button.dataset.i];
    choosePlace(place.lat, place.lon, button);
  });

  $("coords").addEventListener("submit", (event) => {
    event.preventDefault();
    choosePlace(Number($("lat").value), Number($("lon").value));
  });
  $("lat").addEventListener("change", () => $("coords").requestSubmit());
  $("lon").addEventListener("change", () => $("coords").requestSubmit());

  $("geo").addEventListener("click", () => {
    if (!navigator.geolocation) return alert("El navegador no permet geolocalització");
    navigator.geolocation.getCurrentPosition(
      (pos) => choosePlace(+pos.coords.latitude.toFixed(3), +pos.coords.longitude.toFixed(3)),
      () => alert("No hem pogut obtenir la ubicació"),
    );
  });
}

function choosePlace(lat, lon, button = null) {
  state.lat = lat;
  state.lon = lon;
  $("lat").value = lat;
  $("lon").value = lon;
  document.querySelectorAll("#places button").forEach((b) => b.classList.toggle("on", b === button));
  loadRecommendations();
}

// ---------- 2. Weather + 3. Recommendations ----------

function renderWeather(weather) {
  const [icon, text] = describeWeather(weather.weather_code);
  document.body.dataset.mood = weather.mood;
  $("weather").innerHTML = `
    <div class="icon">${icon}</div>
    <div>
      <h2><span class="step">2</span> El temps</h2>
      <div class="temp">${weather.simulated ? "Simulat" : Math.round(weather.temperature) + "°C"}</div>
      <div class="desc">${text} · regió <code>${esc(weather.region_key)}</code></div>
      <div class="mood">Estat d'ànim: ${esc(MOODS[weather.mood] || weather.mood)}</div>
    </div>
    <div class="meta">${weather.simulated ? `
      <span class="badge simulated">temps simulat</span>
      <span>no és el temps real: Open-Meteo no s'ha cridat</span>` : `
      <span class="badge ${esc(weather.cache)}">cache ${esc(weather.cache)}</span>
      <span>${CACHE_TEXT[weather.cache] || ""}</span>
      <span>llegit ${ago(weather.fetched_at)} · TTL 30 min</span>`}
    </div>`;
}

function renderCard(item, index) {
  const placeholder = item.type === "book" ? "📖" : "🎬";
  const cover = item.image
    ? `<img src="${esc(item.image)}" alt="" loading="lazy" onerror="this.replaceWith('${placeholder}')">`
    : placeholder;
  const sub = item.type === "book"
    ? [item.authors?.slice(0, 2).join(", "), item.year].filter(Boolean).join(" · ")
    : [item.release_date?.slice(0, 4), item.rating ? `★ ${item.rating.toFixed(1)}` : null].filter(Boolean).join(" · ");
  const tags = item.genres.map((g) => `<span class="tag">${esc(GENRES[g] || g)}</span>`).join("");
  const why = item.why.map((w) => `<li>${esc(w)}</li>`).join("");
  return `
    <article class="card" style="animation-delay:${index * 60}ms">
      <div class="cover">${cover}<span class="rank">#${index + 1}</span></div>
      <div class="card-body">
        <h3>${esc(item.title)}</h3>
        <div class="sub">${esc(sub)}</div>
        <div class="tags">${tags}</div>
        <div class="score">score ${item.score.toFixed(3)}<div class="bar"><i style="width:${item.score * 100}%"></i></div></div>
        <ul class="why">${why}</ul>
      </div>
    </article>`;
}

function renderGroup(title, items) {
  if (!items) return "";
  if (!items.length) return `<h3 class="group-title">${title}</h3><p class="empty">Cap resultat.</p>`;
  return `<h3 class="group-title">${title}</h3><div class="cards">${items.map(renderCard).join("")}</div>`;
}

async function loadRecommendations() {
  if (state.lat === null) return;
  const params = new URLSearchParams({ lat: state.lat, lon: state.lon, type: state.type, limit: state.limit });
  if (state.genre) params.set("genre", state.genre);
  if (state.simulate) params.set("weather_code", state.simulate);
  $("recs").innerHTML = `<p class="empty">Carregant…</p>`;
  // Only the newest request may paint: a slow answer for an old place must not overwrite a newer one
  const request = ++state.request;
  try {
    const { status, body } = await api("GET", `/recommendations?${params}`);
    if (request !== state.request) return;
    if (status === 503) throw new Error(body.detail);
    renderWeather(body.weather);
    $("weights").textContent = "score = " + Object.entries(body.weights)
      .map(([factor, w]) => `${w.toFixed(2)}·${factor}`).join(" + ");
    $("notes").innerHTML = body.notes.map((n) => `<li>${esc(n)}</li>`).join("");
    $("recs").innerHTML = renderGroup("Llibres", body.books) + renderGroup("Pel·lícules", body.movies);
  } catch (error) {
    if (request !== state.request) return;
    // Clear what belonged to the previous place, so nothing old is shown as current
    document.body.dataset.mood = "none";
    $("weather").innerHTML = `<p class="placeholder">Sense dades del temps per a aquest lloc.</p>`;
    $("weights").textContent = "";
    $("notes").innerHTML = "";
    $("recs").innerHTML = `<p class="empty">No s'han pogut carregar: ${esc(error.message)}</p>`;
  }
}

function setupFilters() {
  $("genre").innerHTML += Object.entries(GENRES).map(([v, label]) => `<option value="${v}">${label}</option>`).join("");
  $("type").addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    state.type = button.dataset.value;
    $("type").querySelectorAll("button").forEach((b) => b.classList.toggle("on", b === button));
    loadRecommendations();
  });
  $("genre").addEventListener("change", () => { state.genre = $("genre").value; loadRecommendations(); });
  $("limit").addEventListener("change", () => { state.limit = Number($("limit").value); loadRecommendations(); });
  // Demo only: force a weather so every mood can be shown, whatever the real sky is
  $("simulate").addEventListener("change", () => {
    state.simulate = $("simulate").value;
    $("simulate").parentElement.classList.toggle("on", state.simulate !== "");
    loadRecommendations();
  });
}

// ---------- 4. Under the hood ----------

const running = {}; // source -> {runId, status} of the run we launched and are waiting for

function renderRun(label, run) {
  if (!run) return `<dt>${label}</dt><dd>—</dd>`;
  // Upserts: "nous" were inserted, "actualitzats" already existed (no duplicates)
  const written = run.inserted == null
    ? `desats ${run.saved}`
    : `nous ${run.inserted} · actualitzats ${run.updated}`;
  return `<dt>${label}</dt><dd>${ago(run.finished_at)} · llegits ${run.read} · ${written}</dd>`;
}

function renderHealth(health) {
  $("overall").className = `badge ${esc(health.status)}`;
  $("overall").textContent = health.status;
  const db = health.database;
  $("db").innerHTML = `<span>MongoDB</span><span class="badge ${db.status}">${esc(db.status)}${db.error ? " · " + esc(db.error) : ""}</span>`;

  $("sources").innerHTML = Object.entries(health.sources).map(([source, info]) => {
    const run = running[source];
    const shown = esc(run ? "running" : info.status);
    return `
      <div class="source">
        <div class="source-top">
          <span class="source-name">${esc(SOURCES[source] || source)}</span>
          <span class="badge ${shown}">${shown}</span>
        </div>
        <dl>
          <dt>refresc</dt><dd>cada ${info.refresh_every_minutes} min</dd>
          ${renderRun("últim OK", info.last_success)}
          ${info.last_error ? renderRun("últim error", info.last_error) : ""}
        </dl>
        ${run?.runId ? `<div class="run-id">HTTP ${run.status} · run_id ${esc(run.runId)}</div>` : ""}
        <div><button data-source="${esc(source)}" ${run ? "disabled" : ""}>▶ Executa ara</button></div>
      </div>`;
  }).join("");
}

async function loadHealth() {
  try {
    const { body } = await api("GET", "/health");
    // A run we launched is finished when /health shows it as the last success or the last error
    for (const [source, { runId }] of Object.entries(running)) {
      const info = body.sources?.[source];
      if (runId && info && (info.last_success?.run_id === runId || info.last_error?.run_id === runId)) {
        delete running[source];
        if (source !== "open-meteo") loadRecommendations(); // the catalogue changed
      }
    }
    renderHealth(body);
  } catch {
    $("overall").className = "badge down";
    $("overall").textContent = "sense API";
  }
}

async function runEtl(source) {
  if (running[source]) return; // a double click must not launch two runs
  running[source] = { runId: null, status: null };
  try {
    const { status, body } = await api("POST", `/etl/${source}/run`);
    running[source] = { runId: body.run_id, status };
  } catch (error) {
    delete running[source];
    await loadHealth();
    return alert(`No s'ha pogut llançar l'ETL ${source}: ${error.message}`);
  }
  await loadHealth();
  // Poll every 2 s until the run shows up in /health (give up after 2 min)
  const started = Date.now();
  const timer = setInterval(async () => {
    if (!running[source] || Date.now() - started > 120000) {
      delete running[source];
      clearInterval(timer);
      return loadHealth();
    }
    await loadHealth();
  }, 2000);
}

$("sources").addEventListener("click", (event) => {
  const button = event.target.closest("button[data-source]");
  if (button) runEtl(button.dataset.source);
});

// ---------- Start ----------

renderPlaces();
setupFilters();
loadHealth();
setInterval(loadHealth, 30000);
choosePlace(PLACES[0].lat, PLACES[0].lon, document.querySelector("#places button"));
