// What the user thinks of each item (like, dislike, read, want to read) and the tastes that come out of it.

// Same actions as FeedbackAction in app/me/router.py: icon, text, and text for a film when it is different
const ACTIONS = {
  like: ["👍", "M'agrada"],
  dislike: ["👎", "No m'agrada"],
  want_to_read: ["🔖", "Vull llegir-lo", "Vull veure-la"],
  read: ["✓", "Ja l'he llegit", "Ja l'he vista"],
};
const OPPOSITE = { like: "dislike", dislike: "like" };

const shownItems = new Map(); // "book:/works/OL1W" -> item on the screen, to know what a button refers to
let toastTimer = 0;

const itemKey = (item) => `${item.type}:${item.id}`;

/** The four buttons of a card. item.feedback = {action: feedback id}, only with login. */
function renderActions(item) {
  shownItems.set(itemKey(item), item);
  return `<div class="actions" data-item="${esc(itemKey(item))}">`
    + Object.entries(ACTIONS).map(([action, [icon, text, filmText]]) => {
      const label = item.type === "movie" && filmText ? filmText : text;
      return `<button data-action="${action}" aria-pressed="${Boolean(item.feedback?.[action])}" title="${esc(label)}" aria-label="${esc(label)}">${icon}</button>`;
    }).join("") + `</div>`;
}

// The API keeps only the id of what you mark. To show its title in your list (profile.js), this browser
// remembers the title, cover and author of everything you mark here.
const ITEMS_KEY = "weathertales.items";

function rememberItem(item) {
  const saved = JSON.parse(localStorage.getItem(ITEMS_KEY)) ?? {};
  saved[itemKey(item)] = { title: item.title, image: item.image ?? null, sub: subtitle(item) };
  localStorage.setItem(ITEMS_KEY, JSON.stringify(saved));
}

const rememberedItem = (key) => (JSON.parse(localStorage.getItem(ITEMS_KEY)) ?? {})[key];

function saveFeedback(item, action) {
  rememberItem(item);
  return api("POST", "/me/feedback", {
    item_id: String(item.id), item_type: item.type, action, genres: item.genres,
  });
}

const removeFeedback = (id) => api("DELETE", `/me/feedback/${id}`);

/** Press a button: save the action, or take it back if it was already on. */
async function toggleFeedback(item, action) {
  const given = item.feedback ?? {};
  let undo = null;
  if (given[action]) {
    await removeFeedback(given[action]);
  } else {
    // The API refuses a like on something disliked, and the other way round: take the old one back first
    const opposite = given[OPPOSITE[action]];
    if (opposite) await removeFeedback(opposite);
    const { body } = await saveFeedback(item, action);
    // Something read is never recommended again, so its card goes away: the only way back is this button
    if (action === "read") undo = () => removeFeedback(body.id);
  }
  return undo;
}

/** Run a change of the feedback, and then show what it did to the tastes and the recommendations. */
async function applyFeedback(change) {
  try {
    const undo = await change();
    if (undo) showToast("Apuntat. No t'ho tornarem a recomanar.", undo);
  } catch (error) {
    showToast(error.message);
  }
  // Also after an error: the screen must show what is really saved
  await Promise.all([loadTastes(), loadRecommendations({ quiet: true })]);
}

function showToast(text, undo = null) {
  clearTimeout(toastTimer);
  $("toast").innerHTML = `<span>${esc(text)}</span>${undo ? `<button>Desfés</button>` : ""}`;
  $("toast").hidden = false;
  if (undo) {
    $("toast").querySelector("button").addEventListener("click", () => {
      $("toast").hidden = true;
      applyFeedback(undo);
    }, { once: true });
  }
  toastTimer = setTimeout(() => { $("toast").hidden = true; }, 8000);
}

/** The panel with one bar per genre. The bars already exist when the tastes change, so CSS animates them. */
async function loadTastes() {
  if (!user) {
    $("tastes").hidden = true;
    return;
  }
  const asked = user.id;
  try {
    const { body } = await api("GET", "/me/insights");
    if (user?.id !== asked) return; // logged out meanwhile
    $("tastes").hidden = false;
    $("tastes-summary").textContent = body.has_taste_profile
      ? `👍 ${body.counts.like} · 👎 ${body.counts.dislike} · 🔖 ${body.counts.want_to_read} · ✓ ${body.counts.read}`
      : "Encara no els coneixem: marca algun llibre o pel·lícula.";
    for (const [genre, value] of Object.entries(body.taste_profile)) {
      const row = $("taste-bars").querySelector(`[data-genre="${genre}"]`);
      row.querySelector("i").style.width = `${value * 100}%`;
      row.querySelector("b").textContent = value.toFixed(2).replace(".", ",");
    }
  } catch (error) {
    console.warn("Could not load the tastes:", error.message);
  }
}

function setupFeedback() {
  $("taste-bars").innerHTML = Object.entries(GENRES).map(([genre, label]) =>
    `<div data-genre="${genre}"><span>${label}</span><div class="bar"><i></i></div><b></b></div>`).join("");

  $("recs").addEventListener("click", async (event) => {
    const button = event.target.closest("[data-action]");
    if (!button) return;
    if (!user) return openAuth("login");
    const group = button.closest(".actions");
    const item = shownItems.get(group.dataset.item);
    for (const one of group.children) one.disabled = true; // one change at a time on each item
    await applyFeedback(() => toggleFeedback(item, button.dataset.action));
  });
}
