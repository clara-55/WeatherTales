# Prova de càrrega

Feta el 20/12/2026 amb Locust (`loadtest/locustfile.py`): 60 s per nivell, usuaris sense login, 0,5-1,5 s entre peticions.
API (1 procés), Mongo 8 local en un contenidor i Locust a la mateixa màquina. Catàleg: 412 llibres i 289 pel·lícules.
**Millora mesurada:** recomanacions precalculades per ciutat (`app/recommendations/precalc.py`). Una execució per nivell.

| Endpoint | Usuaris | Versió | Peticions/s | Mediana (ms) | p95 (ms) | Errors |
|---|---|---|---|---|---|---|
| `/recommendations` | 10 | abans | 4,9 | 41 | 58 | 0 % |
| `/recommendations` | 10 | després | 4,8 | 10 | 15 | 0 % |
| `/recommendations` | 50 | abans | 24,3 | 40 | 74 | 0 % |
| `/recommendations` | 50 | després | 24,8 | 11 | 23 | 0 % |
| `/analytics/map` | 10 | abans | 4,7 | 15 | 24 | 0 % |
| `/analytics/map` | 10 | després | 5,0 | 27 | 35 | 0 % |
| `/analytics/map` | 50 | abans | 24,2 | 16 | 36 | 0 % |
| `/analytics/map` | 50 | després | 24,2 | 30 | 48 | 0 % |

- `/recommendations` baixa perquè ja no llegeix ni puntua tot el catàleg a cada petició.
- `/analytics/map` puja perquè ara també retorna ciutat, festiu, llibre i pel·lícula: la resposta passa de 8 KB a 51 KB.
- Les peticions/s no canvien perquè les marca l'espera dels usuaris simulats: no hem arribat al màxim de l'API.
- La millora no s'aplica amb login, amb filtre de gènere ni fora de les 41 ciutats: allà es calcula al moment.
