// The world map: an SVG drawn by us, without libraries.
// Its units are degrees of longitude, so a city is placed with x = longitude and y = mapY(latitude).

// What each button shows: the area that must fit, in map units (a bit to the west, where the city card is)
const VIEWS = {
  world: { x: -180, y: -110, w: 360, h: 180 },
  europe: { x: -19, y: -70, w: 46, h: 37 },
  iberia: { x: -12.5, y: -51.5, w: 16, h: 12 },
};
const MIN_WIDTH = 5; // closest zoom, in degrees

const map = {
  cities: [],              // regions of /analytics/map that are one of our cities
  selected: null,          // name of the chosen city, or null for any other point
  mood: null,              // mood highlighted from the legend
  view: { cx: 0, cy: -20, w: 360 }, // centre and width of what we see; the height follows the screen
  animation: 0,
};

const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");

/** Mercator projection, the same as in tools/build-world-map.mjs. SVG y grows downwards, so north is negative. */
function mapY(lat) {
  const radians = Math.max(-85, Math.min(85, lat)) * Math.PI / 180;
  return -Math.log(Math.tan(Math.PI / 4 + radians / 2)) * 180 / Math.PI;
}

// ---------- View: zoom and drag ----------

const aspect = () => $("map").clientWidth / $("map").clientHeight;

/** Move the view, never further than the edges of the world. */
function setView({ cx, cy, w }) {
  if (!$("map").clientWidth) return; // the page with the map is hidden (profile): nothing to fit yet
  const world = VIEWS.world;
  const widest = Math.max(world.w, world.h * aspect());
  w = Math.max(MIN_WIDTH, Math.min(widest, w));
  const h = w / aspect();
  // Keep the centre where the view stays inside, or in the middle if the view is bigger than the world
  const keep = (centre, start, size, seen) => seen >= size ? start + size / 2
    : Math.max(start + seen / 2, Math.min(start + size - seen / 2, centre));
  cx = keep(cx, world.x, world.w, w);
  cy = keep(cy, world.y, world.h, h);
  map.view = { cx, cy, w };
  $("map").setAttribute("viewBox", `${cx - w / 2} ${cy - h / 2} ${w} ${h}`);
  // Units per pixel: the markers are scaled with it, so they keep their size on the screen
  $("map").style.setProperty("--unit", w / $("map").clientWidth);
  $("map").classList.toggle("close", w < 70); // room enough for the weather icons
}

/** Travel to a view in 0.7 s. */
function flyTo(target) {
  cancelAnimationFrame(map.animation);
  if (reducedMotion.matches) return setView(target);
  const from = map.view;
  const started = performance.now();
  const step = (now) => {
    const t = Math.min(1, Math.max(0, (now - started) / 700));
    const eased = 1 - (1 - t) ** 3; // fast first, slow at the end
    const between = (a, b) => a + (b - a) * eased;
    setView({
      cx: between(from.cx, target.cx),
      cy: between(from.cy, target.cy),
      w: from.w * (target.w / from.w) ** eased, // zoom multiplies, so this looks constant
    });
    if (t < 1) map.animation = requestAnimationFrame(step);
  };
  map.animation = requestAnimationFrame(step);
}

function showArea({ x, y, w, h }) {
  flyTo({ cx: x + w / 2, cy: y + h / 2, w: Math.max(w, h * aspect()) });
}

/** Zoom keeping still the point under the mouse. */
function zoomAt(event, factor) {
  cancelAnimationFrame(map.animation);
  const box = $("map").getBoundingClientRect();
  const { cx, cy, w } = map.view;
  const fromCentreX = ((event.clientX - box.left) / box.width - 0.5) * w;
  const fromCentreY = ((event.clientY - box.top) / box.height - 0.5) * w / aspect();
  const widest = Math.max(VIEWS.world.w, VIEWS.world.h * aspect());
  const newWidth = Math.max(MIN_WIDTH, Math.min(widest, w * factor));
  const moved = 1 - newWidth / w;
  setView({ cx: cx + fromCentreX * moved, cy: cy + fromCentreY * moved, w: newWidth });
}

function setupDrag() {
  const svg = $("map");
  let last = null;
  let dragging = false;
  svg.addEventListener("pointerdown", (event) => {
    if (event.button !== 0 || !event.isPrimary) return;
    last = { x: event.clientX, y: event.clientY };
    dragging = false;
  });
  svg.addEventListener("pointermove", (event) => {
    if (!last || !event.isPrimary) return;
    const dx = event.clientX - last.x;
    const dy = event.clientY - last.y;
    if (!dragging) {
      if (Math.hypot(dx, dy) < 5) return; // a click with a shaky hand is still a click
      dragging = true;
      cancelAnimationFrame(map.animation);
      svg.setPointerCapture(event.pointerId); // from now on the click goes to the map, not to a city
    }
    const unit = map.view.w / svg.clientWidth;
    setView({ ...map.view, cx: map.view.cx - dx * unit, cy: map.view.cy - dy * unit });
    last = { x: event.clientX, y: event.clientY };
  });
  const stop = () => { last = null; };
  svg.addEventListener("pointerup", stop);
  svg.addEventListener("pointercancel", stop);
  svg.addEventListener("pointerleave", () => { if (!dragging) stop(); });
}

// ---------- Night ----------

/** Shade the half of the Earth where it is night now. Approximate: it can be a few degrees off. */
function renderNight() {
  const now = new Date();
  const day = (now - Date.UTC(now.getUTCFullYear(), 0, 1)) / 86400000;
  // Latitude of the sun: from -23.44 (21 December) to +23.44 (21 June). Never exactly 0: we divide by it
  const sunLat = -23.44 * Math.cos(2 * Math.PI * (day + 10) / 365) || 0.01;
  // Longitude of the sun: 0 at 12:00 UTC, and 15 degrees west every hour
  const sunLon = 180 - (day % 1) * 360;
  const rad = Math.PI / 180;
  const edge = [];
  for (let lon = -180; lon <= 180; lon += 2) {
    const lat = Math.atan(-Math.cos((lon - sunLon) * rad) / Math.tan(sunLat * rad)) / rad;
    edge.push(`${lon} ${mapY(lat).toFixed(2)}`);
  }
  const darkPole = mapY(sunLat > 0 ? -85 : 85); // the pole where it is winter
  $("night").setAttribute("d", `M-180 ${darkPole}L${edge.join("L")}L180 ${darkPole}Z`);
}

// ---------- Cities ----------

function renderCities() {
  $("cities").innerHTML = map.cities.map((city) => {
    const [icon, text] = describeWeather(city.weather_code);
    const label = `${city.city}: ${Math.round(city.temperature)}°C, ${text}`;
    return `
      <g transform="translate(${city.lon} ${mapY(city.lat)})">
        <g class="city" data-city="${esc(city.city)}" data-mood="${esc(city.mood)}" tabindex="0" role="button" aria-label="${esc(label)}">
          <title>${esc(label)}</title>
          <circle class="hit" r="13"/><circle class="halo" r="11"/><circle class="dot" r="5"/>
          <text class="icon" y="-9">${icon}</text>
          <text class="name" y="19">${esc(city.city)}</text>
        </g>
      </g>`;
  }).join("");

  const byName = [...map.cities].sort((a, b) => a.city.localeCompare(b.city, "ca"));
  $("city-select").innerHTML = `<option value="">Tria una ciutat…</option>`
    + byName.map((c) => `<option>${esc(c.city)}</option>`).join("");

  const count = (mood) => map.cities.filter((c) => c.mood === mood).length;
  $("legend").innerHTML = Object.entries(MOODS).filter(([mood]) => count(mood)).map(([mood, label]) =>
    `<button data-mood="${mood}"><i></i>${label} <b>${count(mood)}</b></button>`).join("");
  highlight();
}

/** Mark the chosen city and dim the ones that are not of the mood picked in the legend. */
function highlight() {
  for (const node of $("cities").querySelectorAll(".city")) {
    node.classList.toggle("on", node.dataset.city === map.selected);
    node.classList.toggle("dim", map.mood !== null && node.dataset.mood !== map.mood);
  }
  for (const button of $("legend").children) {
    button.setAttribute("aria-pressed", button.dataset.mood === map.mood);
  }
  $("city-select").value = map.cities.some((c) => c.city === map.selected) ? map.selected : "";
}

function renderPick(kind, item) {
  if (!item) return "";
  const symbol = kind === "book" ? "📖" : "🎬";
  const cover = item.image ? `<img src="${esc(item.image)}" alt="" onerror="this.replaceWith('${symbol}')">` : symbol;
  return `
    <div class="pick">
      <div class="pick-cover">${cover}</div>
      <div><small>${kind === "book" ? "Llibre" : "Pel·lícula"}</small>${esc(item.title)}</div>
    </div>`;
}

function renderCityCard() {
  const city = map.cities.find((c) => c.city === map.selected);
  $("city-card").hidden = !city;
  if (!city) return;
  const [icon, text] = describeWeather(city.weather_code);
  const country = new Intl.DisplayNames("ca", { type: "region" }).of(city.country);
  const holiday = city.holiday && `🎉 ${esc(city.holiday.local_name || city.holiday.name)} · `
    + parseDate(city.holiday.date).toLocaleDateString("ca", { day: "numeric", month: "long", timeZone: "UTC" });
  $("city-card").innerHTML = `
    <div class="city-head">
      <div><h3>${esc(city.city)}</h3><small>${esc(country)}</small></div>
      <div class="city-temp">${icon} ${Math.round(city.temperature)}°</div>
    </div>
    <div class="city-mood">${text} · ${esc(MOODS[city.mood] || city.mood)}</div>
    ${holiday ? `<div class="city-holiday">${holiday}</div>` : ""}
    ${renderPick("book", city.book)}${renderPick("movie", city.movie)}
    <button id="see-recs" class="primary">Veure les recomanacions ↑</button>`;
}

/** Show on the map the place chosen anywhere in the web: a city, or a point with a pin. */
function markPlace(lat, lon, cityName) {
  map.selected = cityName;
  $("pin").setAttribute("transform", `translate(${lon} ${mapY(lat)})`);
  highlight();
  renderCityCard();
}

function pickCity(name) {
  const city = map.cities.find((c) => c.city === name);
  if (city) choosePlace(city.lat, city.lon, name);
  return city;
}

async function loadMap() {
  try {
    const { body } = await api("GET", "/analytics/map?limit=200");
    // The endpoint also has cells asked by users, which are not one of our cities
    map.cities = body.regions.filter((region) => region.city);
    $("map-status").textContent = map.cities.length ? "" : "Encara no hi ha dades de cap ciutat.";
    renderCities();
    renderCityCard();
  } catch (error) {
    if (!map.cities.length) $("map-status").textContent = `No s'ha pogut carregar el mapa: ${error.message}`;
  }
}

function setupMap() {
  setView(map.view);
  showArea(VIEWS.world);
  renderNight();
  setupDrag();
  new ResizeObserver(() => setView(map.view)).observe($("map"));

  $("cities").addEventListener("click", (event) => pickCity(event.target.closest(".city")?.dataset.city));
  $("cities").addEventListener("keydown", (event) => {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault(); // the space bar would scroll the page
    pickCity(event.target.closest(".city")?.dataset.city);
  });
  $("city-select").addEventListener("change", () => {
    const city = pickCity($("city-select").value);
    if (city) flyTo({ cx: city.lon, cy: mapY(city.lat), w: Math.min(map.view.w, 45) });
  });
  $("legend").addEventListener("click", (event) => {
    const mood = event.target.closest("button")?.dataset.mood;
    if (!mood) return;
    map.mood = map.mood === mood ? null : mood;
    highlight();
  });
  $("city-card").addEventListener("click", (event) => {
    if (event.target.id === "see-recs") {
      $("weather").scrollIntoView({ behavior: reducedMotion.matches ? "auto" : "smooth" });
    }
  });
  $("map-tools").addEventListener("click", (event) => {
    const { view, zoom } = event.target.dataset;
    if (view) showArea(VIEWS[view]);
    if (zoom) flyTo({ ...map.view, w: map.view.w * Number(zoom) });
  });
  // Only with Ctrl (or a trackpad pinch, which the browser sends as Ctrl): the plain wheel scrolls the page
  $("map").addEventListener("wheel", (event) => {
    if (!event.ctrlKey) return;
    event.preventDefault();
    zoomAt(event, Math.exp(Math.max(-50, Math.min(50, event.deltaY)) * 0.01));
  }, { passive: false });
  $("map").addEventListener("dblclick", (event) => zoomAt(event, 0.5));

  loadMap();
  setInterval(() => { loadMap(); renderNight(); }, 5 * 60000);
}
