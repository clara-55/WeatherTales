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
- **Commit:** 97da111

### 6. Botons de m'agrada, no m'agrada, vull llegir i llegit (20/12/2026, model Claude Opus 5.5)

> fet, seguim amb els botons de m'agrada i llegit

- **Resultat:**
  - `app/static/feedback.js` (nou): quatre botons a cada obra, "Desfés" en marcar-la com a llegida i panell "Els teus gustos"
    amb una barra per gènere.
  - `app/static/app.js`, `auth.js`, `index.html` i `style.css`: fletxes que diuen quines obres pugen o baixen quan canvien els gustos.
  - `app/recommendations/router.py` i `service.py`: amb login, cada obra porta `feedback`, el que l'usuari ja hi ha marcat.
    L'API no ho deia enlloc i, en recarregar la web, els botons haurien sortit sense marcar.
  - `tests/test_recommendations.py` i `tests/test_web.py`: proves del que és nou.
- **Correccions:**
  - La IA va corregir que les fletxes comparessin amb posicions massa antigues.
  - Correcció demanada per l'Agustí:

    > pots ajustar que els llibres es veuen desquadrats degut a que alguna portade és mes petita que una altra? per a que quedi més ordenat

    Una portada alta estirava el seu marc i empenyia el text. Ara tots els marcs fan el mateix, i els títols, etiquetes i
    puntuacions de cada fila queden a la mateixa alçada.
- **Comprovat per la IA:** tests del repo i recorregut en un navegador automatitzat contra una base de dades temporal
  (votar, canviar de vot, desfer, recarregar, error de l'API, teclat, sortir i mòbil).
- **Commit:** 419ec0b

### 7. Estil de revista, fora l'ETL i pàgina de perfil (21/12/2026, model Claude Opus 5.5)

> aplica aquest estil al frontend actual, tenint en compte que treiem tota la part de gestió d'ETL, es podria crear una pagina de perfil d'usuari amb el que ja tenim?

"Aquest estil" és la proposta B (revista) que vam triar amb la Clara entre quatre dissenys fets amb Claude Design, amb el
fons que canvia segons el temps com a la primera versió.

- **Resultat:**
  - `app/static/style.css`: estil de revista (Fraunces + Inter). Cada estat d'ànim (`body[data-mood]`) canvia el cel de
    la franja del titular, el to del paper i el color dels botons; amb tempesta la pàgina passa a "edició de nit".
  - `app/static/index.html` i `app.js`: el temps fa de titular ("Plou a Lleida. Dia de manta i sofà."), la millor obra
    surt gran com a "La tria del dia", el mapa va a sota i al peu hi ha "Com triem" (els pesos en paraules) i els gustos.
    S'ha tret el panell "Sota el capó" (estat de les fonts, botons per executar els ETL) i el registre de peticions.
  - `app/static/profile.js` (nou): pàgina `#perfil` amb les dades de l'usuari (nom, correu, gèneres i contrasenya, amb
    `PUT /users/{id}`), els seus gustos (`/me/insights`) i la seva llista (`/me/library`), d'on es pot treure una obra.
  - `app/static/api.js`, `auth.js`, `map.js` i `feedback.js`: sense el registre de peticions ni `/health`, enllaç al
    perfil, el mapa no es recalcula mentre està amagat, i el navegador recorda el títol de les obres que marques
    (l'API només en desa l'id).
  - `app/recommendations/router.py`: els gustos es calculen a cada petició en lloc de llegir el `taste_profile` desat,
    perquè si canvies els gèneres al perfil les recomanacions ho tinguin en compte de seguida.
  - `tests/test_web.py` i `tests/test_recommendations.py`: es serveix `profile.js`, i els gustos segueixen els gèneres
    acabats de triar.
- **Correccions:** la línia del festiu quedava a la columna de la dreta de la portada.
- **Comprovat per la IA:** tests del repo i recorregut en un navegador automatitzat contra una base de dades temporal
  (portada amb diferents temps, botons, perfil, canviar gèneres, treure de la llista i mòbil).
- **Commit:** 419ec0b

### 8. Títols a la llista del perfil i gustos al dia (21/12/2026, model Claude Opus 5.5)

> Fes-ho tu

Resposta a la proposta de la IA: que `/me/library` retorni el títol de cada obra des del catàleg, i que `/me/insights`
calculi els gustos a cada petició. Tots dos canvis són a `app/me/router.py`, de la Clara.

- **Resultat:**
  - `app/me/router.py`: `/me/library` busca les obres marcades a `books` i `movies` (una consulta per tipus) i afegeix
    `work` a cada element, amb els mateixos camps que una recomanació, o `null` si l'obra ja no és al catàleg.
    `/me/insights` calcula el `taste_profile` amb els gèneres actuals en lloc de llegir el desat.
  - `app/static/profile.js` i `feedback.js`: la llista fa servir el títol, la portada i l'autor o l'any que dona l'API,
    i s'ha tret la memòria de títols del navegador. Si l'obra ja no és al catàleg, surt l'enllaç a Open Library o TMDB.
  - `tests/test_me.py` (nou): títols de la llista (també amb l'id de TMDB, que és número al catàleg i text al
    feedback) i gustos que segueixen els gèneres acabats de triar.
- **Comprovat per la IA:** tests del repo, crides a l'API i la pàgina del perfil en un navegador automatitzat contra una
  base de dades temporal.
- **Commit:** 98e74e9

### 9. Panell d'administració (21/12/2026, model Claude Opus 5.5)

> una cosa que em pregunto, no podries fer l'admin panel? És molt complicat?

> sí, però estarà a un panell que només sera visible i acessible per els admins

- **Resultat:**
  - `app/static/admin.js` (nou): pàgina `#admin`, "La sala de màquines", només per a administradors:
    - **Fonts de dades:** l'estat de cada font i de la base de dades (`/health`), l'última execució bona i l'últim
      error, i un botó "Executa ara" (`POST /etl/{source}/run`) que espera que l'ETL acabi i en diu el resultat.
    - **Usuaris:** llista paginada amb filtre per rol (`GET /users`), canvi de rol (`PUT /users/{id}/role`) i baixa
      amb confirmació (`DELETE /users/{id}`). A tu mateix no et pots treure l'admin ni donar-te de baixa.
    - **Ús de l'API:** endpoints i usuaris amb més peticions, errors i temps mitjà, i les últimes execucions dels ETL
      (`/analytics/usage`).
  - `app/static/index.html`, `style.css`, `auth.js` i `app.js`: l'enllaç "Administració" només surt als admins, i
    `#admin` porta a la portada qualsevol altre usuari. Amagar-ho és per comoditat: la protecció de veritat és que
    l'API respon 401 o 403 a aquests endpoints si no ets admin.
  - `tests/test_web.py`: es serveix `admin.js`.
- **Correccions:** les targetes de les fonts quedaven estretes i la taula d'endpoints no hi cabia; ara la taula ocupa
  tota l'amplada. L'espera de l'ETL va passar de 3 a 5 minuts: sense token, TMDB va trigar 3 minuts a fallar perquè
  reintenta cada crida.
- **Comprovat per la IA:** tests del repo i el panell en un navegador automatitzat contra una base de dades temporal:
  com a admin (fonts, usuaris, ús, executar un ETL que falla, mòbil) i com a usuari normal (no veu l'enllaç, `#admin`
  el torna a la portada i l'API li respon 403).
- **Commit:** pendent

<!-- Plantilla per a cada prompt nou:

### N. Títol (data, model)

> prompt literal

- **Resultat:** fitxers creats o canviats
- **Correccions:** què fallava o què es va demanar de canviar
- **Commit:** hash
-->
