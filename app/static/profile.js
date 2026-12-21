// The profile page: who you are (GET and PUT /users/{id}), your tastes (/me/insights) and your list (/me/library).

let libraryStatus = "want_to_read"; // which list is shown: "want_to_read" or "read"

/** The genre checkboxes, the same ones as in the sign-up form. */
function genreBoxes() {
  return Object.entries(GENRES)
    .map(([value, label]) => `<label><input type="checkbox" value="${value}"><span>${label}</span></label>`).join("");
}

function showMessage(id, text, ok) {
  $(id).textContent = text;
  $(id).className = `message ${ok ? "ok" : "bad"}`;
}

// ---------- Who you are ----------

function renderProfileHead() {
  const since = parseDate(user.created_at)
    .toLocaleDateString("ca", { day: "numeric", month: "long", year: "numeric" });
  $("profile-name").textContent = user.name;
  $("profile-since").textContent = `${user.email} · membre des del ${since}${isAdmin() ? " · administrador" : ""}`;
}

function fillProfileForm() {
  $("profile-input-name").value = user.name;
  $("profile-input-email").value = user.email;
  const chosen = new Set(user.preferences.genres);
  for (const box of $("profile-genres").querySelectorAll("input")) box.checked = chosen.has(box.value);
  $("profile-message").textContent = "";
}

/** Send only what changed: the API refuses a PUT with no changes. */
async function saveProfile(event) {
  event.preventDefault();
  const name = $("profile-input-name").value.trim();
  const email = $("profile-input-email").value.trim();
  const genres = [...$("profile-genres").querySelectorAll("input:checked")].map((box) => box.value);
  // Same rule as Preferences in app/users/models.py
  if (genres.length && (genres.length < 3 || genres.length > 5)) {
    return showMessage("profile-message", "Tria entre 3 i 5 gèneres, o cap.", false);
  }
  const changes = {};
  if (name !== user.name) changes.name = name;
  if (email.toLowerCase() !== user.email) changes.email = email;
  const before = [...user.preferences.genres].sort().join();
  if ([...genres].sort().join() !== before) changes.preferences = { genres };
  if (!Object.keys(changes).length) return showMessage("profile-message", "No hi ha cap canvi.", true);

  const button = $("profile-form").querySelector("button");
  button.disabled = true;
  try {
    user = (await api("PUT", `/users/${user.id}`, changes)).body;
    renderAccount();
    renderProfileHead();
    fillProfileForm();
    showMessage("profile-message", "Desat.", true);
    if (changes.preferences) {
      loadInsights();
      loadTastes();
      loadRecommendations({ quiet: true });
    }
  } catch (error) {
    showMessage("profile-message", error.message, false);
  } finally {
    button.disabled = false;
  }
}

async function savePassword(event) {
  event.preventDefault();
  const button = $("password-form").querySelector("button");
  button.disabled = true;
  try {
    await api("PUT", `/users/${user.id}`, { password: $("new-password").value });
    $("password-form").reset();
    showMessage("password-message", "Contrasenya canviada.", true);
  } catch (error) {
    showMessage("password-message", error.message, false);
  } finally {
    button.disabled = false;
  }
}

// ---------- Your tastes ----------

const COUNTS = { like: "M'agrada", dislike: "No m'agrada", want_to_read: "A la llista", read: "Llegits o vistos" };

async function loadInsights() {
  try {
    const { body } = await api("GET", "/me/insights");
    $("profile-counts").innerHTML = Object.entries(COUNTS)
      .map(([action, label]) => `<div><b>${body.counts[action]}</b><span>${label}</span></div>`).join("");
    $("profile-summary").textContent = body.has_taste_profile
      ? "Cada barra va de 0 a 1: els gèneres que has triat i el que has marcat com a m'agrada, llegit o pendent."
      : "Encara no et coneixem: tria uns gèneres o marca algun llibre o pel·lícula.";
    for (const [genre, value] of Object.entries(body.taste_profile)) {
      const row = $("profile-bars").querySelector(`[data-genre="${genre}"]`);
      row.querySelector("i").style.width = `${value * 100}%`;
      row.querySelector("b").textContent = value.toFixed(2).replace(".", ",");
    }
  } catch (error) {
    $("profile-summary").textContent = `No s'han pogut carregar els gustos: ${error.message}`;
  }
}

// ---------- Your list ----------

/** Where to see an item we have no title for: its page in Open Library or TMDB. */
function sourceLink({ item_type, item_id }) {
  return item_type === "book"
    ? `https://openlibrary.org${item_id}`
    : `https://www.themoviedb.org/movie/${encodeURIComponent(item_id)}`;
}

function renderLibraryItem(entry) {
  const kind = entry.item_type === "book" ? "Llibre" : "Pel·lícula";
  // The API only keeps the id: the title comes from what this browser saw when you marked it (feedback.js)
  const seen = rememberedItem(`${entry.item_type}:${entry.item_id}`);
  const added = parseDate(entry.created_at).toLocaleDateString("ca", { day: "numeric", month: "long" });
  const genres = entry.genres.map((g) => GENRES[g] || g).join(", ");
  const title = seen
    ? `<strong>${esc(seen.title)}</strong>`
    : `<strong>${kind}</strong> <a href="${esc(sourceLink(entry))}" target="_blank" rel="noopener">veure-ho ↗</a>`;
  const cover = seen?.image ? `<img src="${esc(seen.image)}" alt="">` : (entry.item_type === "book" ? "📖" : "🎬");
  return `
    <li>
      <div class="pick-cover">${cover}</div>
      <div>${title}<span class="sub">${esc([kind, seen?.sub, genres, `afegit el ${added}`].filter(Boolean).join(" · "))}</span></div>
      <button data-remove="${esc(entry.id)}">Treu</button>
    </li>`;
}

async function loadLibrary() {
  const asked = libraryStatus;
  try {
    const { body } = await api("GET", `/me/library?status=${asked}`);
    if (asked !== libraryStatus) return; // the other tab was chosen meanwhile
    $("library").innerHTML = body.items.length
      ? body.items.map(renderLibraryItem).join("")
      : `<li class="empty">${asked === "read" ? "Encara no has marcat res com a llegit o vist." : "Encara no hi has afegit res."}</li>`;
  } catch (error) {
    $("library").innerHTML = `<li class="empty">No s'ha pogut carregar la llista: ${esc(error.message)}</li>`;
  }
}

async function removeFromLibrary(button) {
  button.disabled = true;
  try {
    await removeFeedback(button.dataset.remove);
  } catch (error) {
    showToast(error.message);
  }
  await Promise.all([loadLibrary(), loadInsights(), loadTastes()]);
  loadRecommendations({ quiet: true }); // something read may be recommended again
}

// ---------- Start ----------

/** Called each time the profile page is shown. */
function loadProfile() {
  if (!user) return;
  renderProfileHead();
  fillProfileForm();
  loadInsights();
  loadLibrary();
}

function setupProfile() {
  $("profile-genres").innerHTML = genreBoxes();
  $("profile-bars").innerHTML = Object.entries(GENRES).map(([genre, label]) =>
    `<div data-genre="${genre}"><span>${label}</span><div class="bar"><i></i></div><b></b></div>`).join("");
  $("profile-form").addEventListener("submit", saveProfile);
  $("password-form").addEventListener("submit", savePassword);
  $("library-status").addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    libraryStatus = button.dataset.value;
    $("library-status").querySelectorAll("button").forEach((b) => b.classList.toggle("on", b === button));
    loadLibrary();
  });
  $("library").addEventListener("click", (event) => {
    const button = event.target.closest("button[data-remove]");
    if (button) removeFromLibrary(button);
  });
}
