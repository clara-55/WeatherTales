// Login, sign-up and logout: the dialog and the account area of the header.

let user = null;       // UserOut of the logged-in user, or null
let authMode = "login"; // what the dialog is doing: "login" or "register"

const isAdmin = () => user?.role === "admin";

/** Find out who the saved tokens belong to. Without a valid session, user stays null. */
async function loadUser() {
  user = null;
  const tokens = readTokens();
  if (tokens) {
    try {
      user = (await api("GET", `/users/${tokenUserId(tokens)}`)).body;
    } catch (error) {
      console.warn("Could not load the user:", error.message);
    }
  }
  renderAccount();
}

function renderAccount() {
  $("nav-profile").hidden = !user;
  $("nav-admin").hidden = !isAdmin();
  $("account").innerHTML = user
    ? `<a href="#perfil">Hola, <b>${esc(user.name)}</b></a>
       ${isAdmin() ? `<span class="badge">admin</span>` : ""}
       <button id="logout">Surt</button>`
    : `<button id="open-login">Entra</button>
       <button id="open-register" class="ghost">Crea un compte</button>`;
}

function setAuthMode(mode) {
  authMode = mode;
  const registering = mode === "register";
  $("auth-title").textContent = registering ? "Crea un compte" : "Entra";
  $("auth-submit").textContent = registering ? "Crea el compte" : "Entra";
  $("auth-switch").textContent = registering ? "Ja tens compte? Entra" : "No tens compte? Crea'n un";
  // A disabled fieldset is neither validated nor sent
  $("register-fields").hidden = $("register-fields").disabled = !registering;
  $("password").autocomplete = registering ? "new-password" : "current-password";
  $("auth-error").textContent = "";
}

function openAuth(mode) {
  $("auth-form").reset();
  setAuthMode(mode);
  $("auth").showModal();
}

async function submitAuth(event) {
  event.preventDefault();
  const email = $("email").value.trim();
  const password = $("password").value;
  const genres = [...document.querySelectorAll("#signup-genres input:checked")].map((box) => box.value);
  $("auth-error").textContent = "";
  // Same rule as Preferences in app/users/models.py
  if (authMode === "register" && genres.length && (genres.length < 3 || genres.length > 5)) {
    $("auth-error").textContent = "Tria entre 3 i 5 gèneres, o cap.";
    return;
  }

  $("auth-submit").disabled = true; // a double click must not create two requests
  try {
    if (authMode === "register") {
      await api("POST", "/auth/register", { email, password, name: $("name").value.trim(), preferences: { genres } });
      setAuthMode("login"); // the account exists now: if the login below fails, only that is left to retry
    }
    saveTokens((await api("POST", "/auth/login", { email, password })).body);
    await loadUser();
    $("auth").close();
    reloadData();
  } catch (error) {
    $("auth-error").textContent = error.message;
  } finally {
    $("auth-submit").disabled = false;
  }
}

async function logout() {
  const { refresh_token } = readTokens() ?? {};
  // Forget the session here first: the user is out even if the API does not answer
  clearTokens();
  user = null;
  renderAccount();
  reloadData();
  if (refresh_token) {
    await api("POST", "/auth/logout", { refresh_token })
      .catch((error) => console.warn("Could not close the session in the API:", error.message));
  }
}

function setupAuth() {
  $("signup-genres").innerHTML = Object.entries(GENRES)
    .map(([value, label]) => `<label><input type="checkbox" value="${value}"><span>${label}</span></label>`).join("");

  $("account").addEventListener("click", (event) => {
    if (event.target.id === "open-login") openAuth("login");
    if (event.target.id === "open-register") openAuth("register");
    if (event.target.id === "logout") logout();
  });
  $("auth-form").addEventListener("submit", submitAuth);
  $("auth-switch").addEventListener("click", () => setAuthMode(authMode === "login" ? "register" : "login"));
  $("auth-close").addEventListener("click", () => $("auth").close());

  // The refresh token expired too (7 days) or was cancelled
  document.addEventListener("session-ended", () => {
    user = null;
    renderAccount();
    loadTastes(); // hides the panel
    showPage(false); // out of the profile
  });
  // Another tab logged in or out: start again with the new session
  window.addEventListener("storage", (event) => {
    if (event.key === TOKENS_KEY && (!event.oldValue || !event.newValue)) location.reload();
  });
}
