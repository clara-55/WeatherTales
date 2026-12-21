// The admin page, only for users with the admin role: data sources and ETL (/health, /etl), users (/users)
// and API usage (/analytics/usage). Hiding it is only for comfort: every one of these endpoints already
// answers 401 or 403 to anyone who is not an admin.

// Same names as ETL_INTERVALS in app/etl/jobs.py
const SOURCES = {
  "open-meteo": "Temps · Open-Meteo",
  "tmdb": "Pel·lícules · TMDB",
  "open-library": "Llibres · Open Library",
  "nager-date": "Festius · Nager.Date",
};
// Same states as check_source in app/health/router.py
const SOURCE_STATES = {
  ok: "Funciona",
  degraded: "Parcial",
  stale: "Endarrerida",
  down: "Caiguda",
  unknown: "Mai executada",
};
const USERS_PAGE = 20;
const ETL_WAIT_SECONDS = 300; // how long we wait for a manual run before we stop asking (a failing source retries each call)

const admin = { users: [], usersRole: "", sources: {} };

const number = (value) => Number(value ?? 0).toLocaleString("ca");
const shortDate = (value) => parseDate(value)?.toLocaleDateString("ca", { day: "numeric", month: "short", year: "numeric" }) ?? "—";

/** The newest run of a source, with or without errors (/health gives the last good one and the last failed one). */
function newestRun(info) {
  const runs = [info?.last_success, info?.last_error].filter(Boolean);
  return runs.sort((a, b) => parseDate(b.finished_at) - parseDate(a.finished_at))[0] ?? null;
}

const lastFinished = (info) => parseDate(newestRun(info)?.finished_at)?.getTime() ?? 0;

// ---------- Data sources and ETL ----------

function renderRun(label, run) {
  if (!run) return `<p class="hint">${label}: mai</p>`;
  const errors = run.errors.length ? ` · ${run.errors.length} errors` : "";
  return `<p class="hint">${label}: ${ago(run.finished_at)} · ${number(run.read)} llegits, ${number(run.saved)} desats${errors}</p>`;
}

function renderSource(source, info) {
  const every = info.refresh_every_minutes >= 1440
    ? `cada ${Math.round(info.refresh_every_minutes / 1440)} dies`
    : `cada ${info.refresh_every_minutes} min`;
  const error = info.last_error?.errors?.[0];
  return `
    <li class="source">
      <div>
        <strong>${esc(SOURCES[source] ?? source)}</strong>
        <span class="state state-${esc(info.status)}">${esc(SOURCE_STATES[info.status] ?? info.status)}</span>
        <p class="hint">S'actualitza sola ${every}.</p>
        ${renderRun("Última bona", info.last_success)}
        ${info.last_error ? renderRun("Últim error", info.last_error) : ""}
        ${error ? `<p class="hint error-text">${esc(error)}</p>` : ""}
        <p class="message" id="run-${esc(source)}" role="status"></p>
      </div>
      <button data-run="${esc(source)}">Executa ara</button>
    </li>`;
}

async function loadSources() {
  try {
    const { body } = await api("GET", "/health");
    admin.sources = body.sources;
    $("admin-database").textContent = `Base de dades: ${body.database.status === "ok" ? "funciona" : "caiguda"} · comprovat ${ago(body.checked_at)}`;
    $("admin-sources").innerHTML = Object.entries(body.sources).map(([s, info]) => renderSource(s, info)).join("");
  } catch (error) {
    // /health answers 503 when the database is down: api() throws with its message
    $("admin-database").textContent = `No s'ha pogut saber l'estat: ${error.message}`;
  }
}

/** POST /etl/{source}/run answers 202 at once: the run goes on in the background, so ask /health until it ends. */
async function runEtl(button) {
  const source = button.dataset.run;
  const before = lastFinished(admin.sources[source]);
  button.disabled = true;
  try {
    await api("POST", `/etl/${source}/run`);
    showMessage(`run-${source}`, "En marxa…", true);
    for (let waited = 0; waited < ETL_WAIT_SECONDS; waited += 4) {
      await new Promise((resolve) => setTimeout(resolve, 4000));
      const { body } = await api("GET", "/health");
      if (lastFinished(body.sources[source]) > before) {
        await Promise.all([loadSources(), loadUsage()]);
        const run = newestRun(admin.sources[source]);
        showMessage(`run-${source}`, `Acabada: ${number(run.saved)} desats${run.errors.length ? `, ${run.errors.length} errors` : ""}.`, !run.errors.length);
        return;
      }
    }
    showMessage(`run-${source}`, "Encara no ha acabat. Torna a carregar el panell d'aquí a una estona.", true);
  } catch (error) {
    showMessage(`run-${source}`, error.message, false);
  } finally {
    button.disabled = false;
  }
}

// ---------- Users ----------

function renderUser(person) {
  const me = person.id === user.id;
  const role = me
    ? `<span class="badge">admin</span>` // the API does not let you take the admin role from yourself
    : `<select data-role="${esc(person.id)}" aria-label="Rol de ${esc(person.name)}">
         <option value="user"${person.role === "user" ? " selected" : ""}>usuari</option>
         <option value="admin"${person.role === "admin" ? " selected" : ""}>admin</option>
       </select>`;
  return `
    <tr>
      <td><strong>${esc(person.name)}</strong>${me ? ` <span class="you">(tu)</span>` : ""}<span class="hint">${esc(person.email)}</span></td>
      <td>${role}</td>
      <td class="hint">${shortDate(person.created_at)}</td>
      <td>${me ? "" : `<button class="ghost danger" data-delete="${esc(person.id)}">Dona de baixa</button>`}</td>
    </tr>`;
}

function renderUsers() {
  $("admin-users").innerHTML = admin.users.length
    ? admin.users.map(renderUser).join("")
    : `<tr><td colspan="4" class="hint">No hi ha cap usuari.</td></tr>`;
}

async function loadUsers({ more = false } = {}) {
  const skip = more ? admin.users.length : 0;
  const role = admin.usersRole ? `&role=${admin.usersRole}` : "";
  try {
    const { body } = await api("GET", `/users?skip=${skip}&limit=${USERS_PAGE}${role}`);
    admin.users = more ? [...admin.users, ...body] : body;
    renderUsers();
    $("users-more").hidden = body.length < USERS_PAGE;
    showMessage("users-message", "", true);
  } catch (error) {
    showMessage("users-message", error.message, false);
  }
}

async function changeRole(select) {
  const person = admin.users.find((p) => p.id === select.dataset.role);
  select.disabled = true;
  try {
    const { body } = await api("PUT", `/users/${person.id}/role`, { role: select.value });
    Object.assign(person, body);
    showMessage("users-message", `${person.name} ara és ${body.role === "admin" ? "administrador" : "usuari"}.`, true);
  } catch (error) {
    select.value = person.role;
    showMessage("users-message", error.message, false);
  } finally {
    select.disabled = false;
  }
}

/** A soft delete: the account is marked with deleted_at and all its sessions are closed. */
async function deleteUser(button) {
  const person = admin.users.find((p) => p.id === button.dataset.delete);
  if (!confirm(`Vols donar de baixa ${person.name} (${person.email})? No podrà tornar a entrar i se li tancaran les sessions.`)) return;
  button.disabled = true;
  try {
    await api("DELETE", `/users/${person.id}`);
    admin.users = admin.users.filter((p) => p !== person);
    renderUsers();
    showMessage("users-message", `${person.name} s'ha donat de baixa.`, true);
  } catch (error) {
    button.disabled = false;
    showMessage("users-message", error.message, false);
  }
}

// ---------- API usage ----------

function statRow(name, stat) {
  return `
    <tr>
      <td>${name}</td>
      <td class="num">${number(stat.count)}</td>
      <td class="num${stat.errors ? " error-text" : ""}">${number(stat.errors)}</td>
      <td class="num">${number(stat.avg_ms)} ms</td>
      <td class="hint">${ago(stat.last_seen)}</td>
    </tr>`;
}

function renderRunRow(run) {
  return `
    <tr>
      <td>${esc(SOURCES[run.source] ?? run.source)}</td>
      <td class="num">${number(run.read)}</td>
      <td class="num">${number(run.saved)}</td>
      <td class="num${run.errors?.length ? " error-text" : ""}">${number(run.errors?.length)}</td>
      <td class="hint">${ago(run.finished_at)}</td>
    </tr>`;
}

async function loadUsage() {
  try {
    const { body } = await api("GET", "/analytics/usage?limit=10");
    const names = Object.fromEntries(admin.users.map((p) => [p.id, p.name]));
    const empty = (columns) => `<tr><td colspan="${columns}" class="hint">Encara no hi ha dades.</td></tr>`;
    $("usage-endpoints").innerHTML = body.request_stats.length
      ? body.request_stats.map((s) => statRow(`<code>${esc(s.method)} ${esc(s.path)}</code>`, s)).join("")
      : empty(5);
    $("usage-users").innerHTML = body.user_stats.length
      ? body.user_stats.map((s) => statRow(esc(names[s.user_id] ?? `usuari …${s.user_id.slice(-6)}`), s)).join("")
      : empty(5);
    $("usage-runs").innerHTML = body.etl_runs.length ? body.etl_runs.map(renderRunRow).join("") : empty(5);
  } catch (error) {
    $("usage-endpoints").innerHTML = `<tr><td colspan="5" class="hint">No s'ha pogut carregar l'ús: ${esc(error.message)}</td></tr>`;
  }
}

// ---------- Start ----------

/** Called each time the admin page is shown. Users first, so the usage table can show their names. */
async function loadAdmin() {
  if (!isAdmin()) return;
  $("admin-since").textContent = `Dades de ${new Date().toLocaleTimeString("ca", { hour: "2-digit", minute: "2-digit" })}.`;
  loadSources();
  await loadUsers();
  loadUsage();
}

function setupAdmin() {
  $("admin-refresh").addEventListener("click", loadAdmin);
  $("admin-sources").addEventListener("click", (event) => {
    const button = event.target.closest("button[data-run]");
    if (button) runEtl(button);
  });
  $("users-role").addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    admin.usersRole = button.dataset.value;
    $("users-role").querySelectorAll("button").forEach((b) => b.classList.toggle("on", b === button));
    loadUsers();
  });
  $("users-more").addEventListener("click", () => loadUsers({ more: true }));
  $("admin-users").addEventListener("change", (event) => {
    if (event.target.matches("select[data-role]")) changeRole(event.target);
  });
  $("admin-users").addEventListener("click", (event) => {
    const button = event.target.closest("button[data-delete]");
    if (button) deleteUser(button);
  });
}
