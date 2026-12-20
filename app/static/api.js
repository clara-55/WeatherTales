// Talks to our own API (same origin): session tokens, fetch and the "Peticions" panel.

const TOKENS_KEY = "weathertales.tokens";

const $ = (id) => document.getElementById(id);

/** Escape text from the API before putting it into HTML. */
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[c]);
}

// ---------- Tokens ----------
// Kept in localStorage, so the session survives a page reload.

function readTokens() {
  return JSON.parse(localStorage.getItem(TOKENS_KEY));
}

function saveTokens({ access_token, refresh_token }) {
  localStorage.setItem(TOKENS_KEY, JSON.stringify({ access_token, refresh_token }));
}

function clearTokens() {
  localStorage.removeItem(TOKENS_KEY);
}

/** The user id inside the access token. Only to know who we are: the API is the one that checks the signature. */
function tokenUserId({ access_token }) {
  const payload = access_token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
  return JSON.parse(atob(payload)).sub;
}

// Each refresh token works only once, so requests that expire together must share one renewal
let renewing = null;

function renewTokens() {
  renewing ??= askNewTokens().finally(() => { renewing = null; });
  return renewing;
}

async function askNewTokens() {
  const used = readTokens()?.refresh_token;
  if (!used) return;
  const response = await send("POST", "/auth/refresh", { refresh_token: used });
  const body = await response.json().catch(() => ({}));
  // Meanwhile the user logged out, or another tab renewed the session: keep what is there now
  if (readTokens()?.refresh_token !== used) return;
  if (response.ok) {
    saveTokens(body);
  } else if (response.status === 401) {
    clearTokens();
    document.dispatchEvent(new Event("session-ended"));
  } else {
    throw new Error(errorText(response.status, body)); // the API is down: the session may still be good
  }
}

// ---------- Requests ----------

/** One fetch(), written in the "Peticions" panel. */
async function send(method, url, data, tokens) {
  const headers = {};
  if (data) headers["Content-Type"] = "application/json";
  if (tokens) headers.Authorization = `Bearer ${tokens.access_token}`;
  const start = performance.now();
  try {
    const response = await fetch(url, { method, headers, body: data && JSON.stringify(data) });
    logRequest(method, url, response.status, performance.now() - start);
    return response;
  } catch {
    logRequest(method, url, "ERR", performance.now() - start);
    throw new Error("No hi ha connexió amb l'API");
  }
}

/** Call the API as the logged-in user, if there is one. Throws an Error with the API's own message. */
async function api(method, url, data) {
  const tokens = readTokens();
  let response = await send(method, url, data, tokens);
  if (response.status === 401 && tokens) {
    // The access token lasts 15 minutes: renew it and try again, only once.
    // If the session is over there are no tokens left, and public endpoints still answer.
    if (readTokens()?.access_token === tokens.access_token) await renewTokens();
    response = await send(method, url, data, readTokens());
  }
  const body = await response.json().catch(() => ({}));
  // /health answers 503 with a normal body (no "error") when the database is down
  if (!response.ok && (body.error || response.status !== 503)) {
    throw new Error(errorText(response.status, body));
  }
  return { status: response.status, body };
}

/** Our errors are {error: {code, message, details}} (app/core/errors.py). */
function errorText(status, { error }) {
  if (!error) return `HTTP ${status}`;
  const details = (error.details || []).map((d) => d.message.replace("Value error, ", ""));
  return [error.message, ...details].join(" · ");
}

function logRequest(method, url, status, ms) {
  const item = document.createElement("li");
  const ok = typeof status === "number" && status < 400;
  item.innerHTML = `<span class="m">${method}</span><span class="s ${ok ? "ok" : "bad"}">${status}</span>`
    + `<span class="u" title="${esc(url)}">${esc(url)}</span><span>${Math.round(ms)} ms</span>`;
  $("log").prepend(item);
  while ($("log").children.length > 40) $("log").lastChild.remove();
}
