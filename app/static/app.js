// WeatherTales web: today's weather as the headline, the recommendations and the map, like a magazine.
// Plain JS, no build step. Uses api.js (requests), auth.js (session), map.js (the map), feedback.js (likes and
// tastes) and profile.js (the profile page), loaded before it.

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

// Same lists as MOOD_GENRES in app/core/genres.py: the genres that fit each mood, best first
const MOOD_GENRES = {
  energic: ["aventura", "comedia", "familiar"],
  reflexiu: ["drama", "historic", "ciencia_ficcio"],
  intrigant: ["misteri", "terror", "fantasia"],
  acollidor: ["romantic", "misteri", "drama"],
  magic: ["fantasia", "familiar", "romantic"],
  intens: ["terror", "misteri", "ciencia_ficcio"],
};

// Second half of the headline: what kind of day it is
const MOOD_HEADLINE = {
  energic: "Dia per sortir d'aventura.",
  reflexiu: "Dia per pensar.",
  intrigant: "Dia de misteris.",
  acollidor: "Dia de manta i sofà.",
  magic: "Dia de contes.",
  intens: "Llums apagats.",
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

/** First half of the headline: what the sky is doing where you are. "Plou a Lleida." */
function weatherHeadline(code, place) {
  const where = place ? `a ${place}` : "on ets";
  if (code === 0) return `Sol ${where}.`;
  if (code <= 3) return `Cel tapat ${where}.`;
  if (code === 45 || code === 48) return `Boira ${where}.`;
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return `Neva ${where}.`;
  if (code >= 95) return `Tempesta ${where}.`;
  if (code >= 51) return `Plou ${where}.`;
  return `El temps ${where}.`;
}

const state = { lat: null, lon: null, place: null, type: "all", genre: "", limit: 5, request: 0 };

// ---------- Helpers ----------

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

/** "romàntic, misteri i drama" */
function listGenres(genres) {
  const names = genres.map((g) => (GENRES[g] || g).toLowerCase());
  return names.length > 1 ? `${names.slice(0, -1).join(", ")} i ${names.at(-1)}` : names.join("");
}

/** "Navidad és d'aquí a 4 dies". Holidays are whole days in UTC, so we count days in UTC too. */
function holidayText(holiday) {
  const now = new Date();
  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
  const days = Math.round((parseDate(holiday.date) - today) / 86400000);
  const when = days <= 0 ? "és avui" : days === 1 ? "és demà" : `és d'aquí a ${days} dies`;
  return `${holiday.local_name || holiday.name} ${when}: pugen les obres que hi encaixen.`;
}

// ---------- 1. Place ----------

function setupPlace() {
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

/** Everything that chooses a place ends here: the map, the list, the coordinates and the geolocation. */
function choosePlace(lat, lon, cityName = null) {
  state.lat = lat;
  state.lon = lon;
  state.place = cityName;
  $("lat").value = lat;
  $("lon").value = lon;
  markPlace(lat, lon, cityName);
  loadRecommendations();
}

// ---------- 2. The cover: the weather as the headline ----------

/** The body's mood paints the whole page: the sky of the cover band and the tint of the paper (style.css). */
function renderWeather(weather, holiday) {
  const [icon, text] = describeWeather(weather.weather_code);
  const mood = MOODS[weather.mood] || weather.mood;
  document.body.dataset.mood = weather.mood;
  const where = state.place ? esc(state.place) : `${state.lat}, ${state.lon}`;
  $("weather").innerHTML = `
    <p class="kicker">${where} · ${Math.round(weather.temperature)} °C · ${esc(text)}</p>
    <div>
      <h1>${esc(weatherHeadline(weather.weather_code, state.place))} ${esc(MOOD_HEADLINE[weather.mood] || "")}</h1>
    </div>
    <div class="temp" aria-hidden="true">${icon}<small>dades ${ago(weather.fetched_at)}</small></div>
    <p class="lede">Estat d'ànim <b>${esc(mood.toLowerCase())}</b>: pugen ${esc(listGenres(MOOD_GENRES[weather.mood] || []))}.</p>
    ${holiday ? `<p class="holiday">${esc(holidayText(holiday))}</p>` : ""}`;
}

// ---------- 3. Recommendations ----------

let ranks = new Map(); // item key -> position, to show who moves when the tastes change

/** "↑2" when the item has gone up since the last answer for the same question. */
function renderMove(item, index) {
  if (!ranks.size) return "";
  const before = ranks.get(itemKey(item));
  if (before === undefined) return `<span class="move up">nou</span>`;
  if (before === index) return "";
  return before > index ? `<span class="move up">↑${before - index}</span>` : `<span class="move down">↓${index - before}</span>`;
}

function renderCover(item, index) {
  const placeholder = item.type === "book" ? "📖" : "🎬";
  const image = item.image
    ? `<img src="${esc(item.image)}" alt="" loading="lazy" onerror="this.replaceWith('${placeholder}')">`
    : placeholder;
  return `<div class="cover">${image}<span class="rank">#${index + 1}</span>${renderMove(item, index)}</div>`;
}

function subtitle(item) {
  return item.type === "book"
    ? [item.authors?.slice(0, 2).join(", "), item.year].filter(Boolean).join(" · ")
    : [item.release_date?.slice(0, 4), item.rating ? `★ ${item.rating.toFixed(1)}` : null].filter(Boolean).join(" · ");
}

const scoreText = (item) => `puntuació ${item.score.toFixed(2).replace(".", ",")}`;

function renderCard(item, index) {
  const tags = item.genres.map((g) => `<span class="tag">${esc(GENRES[g] || g)}</span>`).join("");
  const why = item.why.map((w) => `<li>${esc(w)}</li>`).join("");
  return `
    <article class="card" style="animation-delay:${index * 60}ms">
      ${renderCover(item, index)}
      ${renderActions(item)}
      <div class="card-body">
        <h3>${esc(item.title)}</h3>
        <div class="sub">${esc(subtitle(item))}</div>
        <div class="tags">${tags}</div>
        <div class="score">${scoreText(item)}<div class="bar"><i style="width:${item.score * 100}%"></i></div></div>
        <ul class="why">${why}</ul>
      </div>
    </article>`;
}

/** The pick of the day: the best book or film of all, big, at the top. */
function renderFeature(item, index) {
  const kind = item.type === "book" ? "Llibre" : "Pel·lícula";
  const genres = item.genres.map((g) => (GENRES[g] || g).toLowerCase()).join(", ");
  return `
    <article class="feature">
      ${renderCover(item, index)}
      <div class="feature-body">
        <p class="kicker">La tria del dia · ${kind}</p>
        <h2>${esc(item.title)}</h2>
        <div class="sub">${esc([subtitle(item), genres, scoreText(item)].filter(Boolean).join(" · "))}</div>
        <ul class="why">${item.why.map((w) => `<li>${esc(w[0].toUpperCase() + w.slice(1))}.</li>`).join("")}</ul>
        ${renderActions(item)}
      </div>
    </article>`;
}

/** A group of cards, without the one already shown as the pick of the day (it keeps its place in the ranking). */
function renderGroup(title, items, featured) {
  if (!items) return "";
  if (!items.length) return `<h2 class="group-title">${title}</h2><p class="empty">Cap resultat.</p>`;
  const cards = items.map((item, index) => (item === featured ? "" : renderCard(item, index))).join("");
  if (!cards) return "";
  return `<h2 class="group-title">${title}</h2><div class="cards">${cards}</div>`;
}

// The four factors of the score (WEIGHTS in app/recommendations/engine.py) and why one may not count
const FACTORS = {
  weather: ["el temps"],
  culture: ["les festes properes", "cap festiu a prop"],
  popularity: ["la popularitat"],
  taste: ["els teus gustos", "encara no els coneixem"],
};

const percent = (weight) => `${Math.round(weight * 100)} %`;

/** The formula of this answer, in words. A factor we cannot compute is named too: the others share its weight. */
function renderWeights(weights) {
  const counted = Object.entries(FACTORS).filter(([factor]) => factor in weights);
  const missing = Object.entries(FACTORS).filter(([factor]) => !(factor in weights));
  let text = "Cada obra rep una puntuació: "
    + counted.map(([factor, [name]]) => `<b>${percent(weights[factor])}</b> ${name}`).join(", ") + ".";
  if (missing.length) {
    text += ` <span class="missing">Ara no compten ${missing.map(([, [name, why]]) => `${name} (${why})`).join(" ni ")},
      i el seu pes es reparteix entre els altres.</span>`;
  }
  $("weights").innerHTML = text;
}

/** quiet: the same question again after a like or a read, so the cards stay until the new ones arrive. */
async function loadRecommendations({ quiet = false } = {}) {
  if (state.lat === null) return;
  const params = new URLSearchParams({ lat: state.lat, lon: state.lon, type: state.type, limit: state.limit });
  if (state.genre) params.set("genre", state.genre);
  if (!quiet) {
    $("recs").innerHTML = `<p class="empty">Carregant…</p>`;
    ranks = new Map();
  }
  // Only the newest request may paint: a slow answer for an old place must not overwrite a newer one
  const request = ++state.request;
  try {
    const { body } = await api("GET", `/recommendations?${params}`);
    if (request !== state.request) return;
    renderWeather(body.weather, body.holiday);
    renderWeights(body.weights);
    $("notes").innerHTML = body.notes.map((n) => `<li>${esc(n)}</li>`).join("");
    const focused = document.activeElement?.closest?.("[data-action]");
    const focusedItem = focused?.parentElement.dataset.item;
    shownItems.clear();

    const books = body.books ?? [];
    const movies = body.movies ?? [];
    const featured = [...books, ...movies].sort((a, b) => b.score - a.score)[0];
    const featuredIndex = featured ? (books.includes(featured) ? books : movies).indexOf(featured) : 0;
    $("recs").classList.toggle("quiet", quiet);
    $("recs").innerHTML = (featured ? renderFeature(featured, featuredIndex) : "")
      + renderGroup("Llibres", body.books, featured) + renderGroup("Pel·lícules", body.movies, featured);

    ranks = new Map();
    for (const items of [books, movies]) {
      items.forEach((item, index) => ranks.set(itemKey(item), index));
    }
    if (focused) { // the buttons are new: keep the keyboard where it was
      const group = [...document.querySelectorAll(".actions")].find((one) => one.dataset.item === focusedItem);
      group?.querySelector(`[data-action="${focused.dataset.action}"]`).focus({ preventScroll: true });
    }
  } catch (error) {
    if (request !== state.request) return;
    // Clear what belonged to the previous place, so nothing old is shown as current
    document.body.dataset.mood = "none";
    $("weather").innerHTML = `<p class="kicker">Sense dades del temps</p><h1>No sabem quin temps fa aquí.</h1>`;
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
}

// ---------- Pages: today and the profile ----------

/** #perfil shows the profile; any other address shows today's page and scrolls to its section.
    askLogin: the user went to the profile without a session (not when the session has just ended). */
// Pages of their own, apart from the home page: who may see each one, and what to load when it is shown
const PAGES = {
  "#perfil": { id: "profile", allowed: () => Boolean(user), load: () => loadProfile() },
  "#admin": { id: "admin", allowed: isAdmin, load: () => loadAdmin() },
};

function showPage(askLogin = true) {
  let page = PAGES[location.hash];
  if (page && !page.allowed()) {
    // Without login, ask for it; logged in without the right role, back home. The API refuses them anyway.
    history.replaceState(null, "", "#avui");
    if (askLogin && !user) openAuth("login");
    page = null;
  }
  $("home").hidden = Boolean(page);
  for (const other of Object.values(PAGES)) $(other.id).hidden = other !== page;
  for (const link of document.querySelectorAll(".nav a")) {
    const current = page ? link.hash === location.hash : link.hash === (location.hash || "#avui");
    if (current) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (page) {
    page.load();
    scrollTo({ top: 0 });
  } else if (location.hash) {
    document.querySelector(location.hash)?.scrollIntoView();
  }
}

// ---------- Start ----------

/** Everything that depends on who is logged in. */
function reloadData() {
  loadRecommendations();
  loadTastes();
  showPage(false);
}

async function start() {
  $("today").textContent = new Date().toLocaleDateString("ca", { weekday: "long", day: "numeric", month: "long" });
  setupPlace();
  setupFilters();
  setupAuth();
  setupFeedback();
  setupProfile();
  setupAdmin();
  await loadUser(); // first, so the first recommendations already know who we are
  loadTastes();
  setupMap();
  window.addEventListener("hashchange", () => showPage());
  showPage();
  choosePlace(41.617, 0.62, "Lleida");
}

start();
