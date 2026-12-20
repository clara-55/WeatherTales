# Registre d'ús d'IA al frontend

Eina: Claude Code. Els prompts són literals, sense corregir. Els textos de la web són en català i el codi i els comentaris, en anglès.
Cada entrada diu què es va demanar, què en va sortir i què es va corregir.

## Fase 1: web de demo (16/12/2026, model Claude Opus 5.5)

Feta per al seguiment, a la branca `demo` (commit `20405af`).

### 1. Crear la web

> podem fer la part de frontend per aquesta demo aixi li podem ensenyar de forma més visual i xula com funciona? i després passem a fer el guió demo?

La IA va proposar HTML, CSS i JavaScript sense frameworks, servits per FastAPI, en una pàgina amb quatre parts: lloc, temps,
recomanacions i estat del sistema. L'Agustí ho va aprovar:

> sí

- **Resultat:** `app/static/index.html`, `style.css` i `app.js`. També `app/main.py` (servir la web) i la imatge i la nota
  de cada obra a la resposta de `/recommendations`.
- **Correccions** (les va trobar una segona revisió, també feta amb IA):
  - Si es triava un lloc lent i de seguida un de ràpid, es podia quedar pintat el primer. Ara només pinta l'última petició.
  - Quan hi havia un error, es veia el temps del lloc anterior com si fos l'actual. Ara es buida.
  - Un doble clic podia llançar dos ETL, i el codi HTTP 202 estava escrit a mà. Ara es bloqueja el botó i es mostra el codi real.

### 2. Simulador de temps

> totes les ciutats de referència que ens has ficat tenen estat d'ànim reflexiu i per tant ens crida els mateixos llibres, com podriem fer per a que ens surtin diferents llibres?

La IA va explicar que totes les ciutats estaven ennuvolades i va donar tres opcions. L'Agustí en va triar una:

> Fem únicament el simulador de temps per a la demo

- **Resultat:** desplegable "Temps" a la web i paràmetre `weather_code` a `/recommendations`, amb un avís visible de "temps simulat".
- **Decisió:** el simulador es queda només a la branca `demo` i no forma part del projecte final.

## Fase 2: frontend final (des del 20/12/2026)

### 3. Punt de partida (model Claude Opus 5.5)

> A partir d'aqui, si que es pot aprofitar el frontend que vam fer per la branca demo, quina és la millor forma per treballar ara i poder guardar tots els prompts del frontend?

> sí, crea el registre i porta app/static a agusti, tambñe donam la info pel Pull Request

- **Resultat:** aquest registre i `app/static/` copiat de la branca `demo` sense canvis.
- **Pendent d'adaptar a l'API actual:**
  - `app/main.py` encara no serveix la web.
  - El simulador s'ha de treure: l'API d'ara ignora `weather_code`.
  - "Executa ara" necessita el login d'un admin.
  - Els errors ara venen a `error.message` i no a `detail`.
  - Falten registre, login, mapa, gràfics i dashboard d'admin.

### 4. Servir la web i login (20/12/2026, model Claude Opus 5.5)

> euler, fem el frontend final de WeatherTales. Llegeix docs/ai-frontend.md del repo, segueix-hi el registre i comença per servir la web i el login

- **Resultat:**
  - `app/main.py` serveix la web a `/` i els fitxers a `/static`.
  - `app/static/api.js` (nou): peticions a l'API, tokens a `localStorage` i renovació automàtica de la sessió.
  - `app/static/auth.js` (nou): entrar, crear compte amb gèneres preferits i sortir.
  - `app/static/app.js`, `index.html` i `style.css`: sense simulador, errors llegits d'`error.message`, font de festius
    i "Executa ara" només per a administradors.
  - `tests/test_web.py` (nou): comprova que la web se serveix.
- **Correccions:** cap de demanada, de moment.
- **Comprovat per la IA:** tests del repo i recorregut en un navegador automatitzat contra una base de dades temporal
  (registre, login, errors, renovació del token, admin, sortir i mòbil).
- **Commit:**  2857d1b

### 5. Mapa del món (20/12/2026, model Claude Opus 5.5)

La IA va proposar dues opcions, la llibreria Leaflet o un SVG propi, i va recomanar Leaflet. L'Agustí va triar l'SVG:

> fes-ho amb svg, tenim total llibertat d'utilitzar IA al frontend aixi que el que creguis que sigui millor i ens creei menys problemes a més de ser més impactant i xulo endavant

- **Resultat:**
  - `app/static/map.js` (nou): mapa SVG sense llibreries, amb zoom, arrossegar, ciutats pintades segons l'estat d'ànim,
    ombra de la nit en temps real i fitxa de cada ciutat. Les dades surten de `GET /analytics/map`.
  - `app/static/world.svg` (nou): dibuix del món, amb dades de Natural Earth (domini públic). El genera `tools/build-world-map.mjs` (nou).
  - `app/static/app.js`, `index.html` i `style.css`: el mapa substitueix la llista curta de ciutats, i el bloc del temps s'adapta al mòbil.
  - `tests/test_web.py`: comprova també els fitxers nous.
- **Correccions** (les va trobar la mateixa IA mirant captures de la web):
  - Les fronteres s'engruixien en acostar-se i tapaven Portugal. Ara fan sempre 1 píxel.
  - La costa es veia massa quadrada: s'havien tret massa punts del dibuix.
  - La fitxa de la ciutat tapava Lisboa a les vistes d'Europa i Península.
- **Correcció demanada per l'Agustí:**

  > mira que la formula a les recomanacions del llibre surt l'antiga

  El càlcul era correcte, però la web amagava els factors que no compten i semblava la fórmula de la primera versió.
  Ara surten sempre els quatre (temps, cultura, popularitat i gustos) i el motiu quan un no compta.
- **Comprovat per la IA:** tests del repo i recorregut en un navegador automatitzat contra una base de dades temporal
  (41 ciutats, zoom, arrossegar, teclat, mòbil, ombra de la nit i què passa si falla l'endpoint).
- **Commit:** pendent

<!-- Plantilla per a cada prompt nou:

### N. Títol (data, model)

> prompt literal

- **Resultat:** fitxers creats o canviats
- **Correccions:** què fallava o què es va demanar de canviar
- **Commit:** hash
-->
