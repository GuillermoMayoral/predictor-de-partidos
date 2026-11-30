# Fuentes de datos xG / xGA (FotMob)

Cada página lista, por equipo, "Goles" y el xG (o xGA) acumulado de la temporada.
No muestra partidos jugados: hay que sacarlos de la tabla de posiciones o confirmarlos a mano.
Formato: https://www.fotmob.com/es-419/leagues/<ID_LIGA>/stats/season/<ID_TEMPORADA>/teams/<expected_goals_team | expected_goals_conceded_team>/<slug>

## Liga MX (liga 230)
Apertura 2026 (temporada 1000000459, 17 partidos por equipo):
- xG:  https://www.fotmob.com/es-419/leagues/230/stats/season/1000000459-Apertura/teams/expected_goals_team/liga-mx
- xGA: https://www.fotmob.com/es-419/leagues/230/stats/season/1000000459-Apertura/teams/expected_goals_conceded_team/liga-mx
Clausura 2026 (histórico anterior): ID de temporada pendiente.

## Champions League (liga 42)
2026/2027 (temporada 47760):
- xG:  https://www.fotmob.com/es-419/leagues/42/stats/season/47760/teams/expected_goals_team/champions-league
- xGA: https://www.fotmob.com/es-419/leagues/42/stats/season/47760/teams/expected_goals_conceded_team/champions-league
2025/2026 (temporada 28184, histórico):
- xG:  https://www.fotmob.com/es-419/leagues/42/stats/season/28184/teams/expected_goals_team
- xGA: https://www.fotmob.com/es-419/leagues/42/stats/season/28184/teams/expected_goals_conceded_team

## LaLiga (liga 87)
2026/2027 (temporada 38843):
- xG:  https://www.fotmob.com/es-419/leagues/87/stats/season/38843/teams/expected_goals_team/laliga
- xGA: https://www.fotmob.com/es-419/leagues/87/stats/season/38843/teams/expected_goals_conceded_team/laliga
2025/2026 (temporada 27233, histórico):
- xG:  https://www.fotmob.com/es-419/leagues/87/stats/season/27233/teams/expected_goals_team
- xGA: https://www.fotmob.com/es-419/leagues/87/stats/season/27233/teams/expected_goals_conceded_team

## Premier League (liga 47)
2026/2027 (temporada 36781):
- xG:  https://www.fotmob.com/es-419/leagues/47/stats/season/36781/teams/expected_goals_team/premier-league
- xGA: https://www.fotmob.com/es-419/leagues/47/stats/season/36781/teams/expected_goals_conceded_team/premier-league
2025/2026 (temporada 27110, histórico):
- xG:  https://www.fotmob.com/es-419/leagues/47/stats/season/27110/teams/expected_goals_team
- xGA: https://www.fotmob.com/es-419/leagues/47/stats/season/27110/teams/expected_goals_conceded_team

## Notas
- Verificación hecha: en Liga MX los goles a favor y en contra suman lo mismo (476), lo que indica que la extracción es completa.
- La extracción la resume una herramienta, no es copia literal: contrastar 2-3 equipos con FotMob antes de apostar.

## Partidos jugados (no vienen en FotMob)
- Premier 2026/27: 12 por equipo (verificado: los goles de FotMob coinciden con la tabla de la jornada 12).
- LaLiga 2026/27: 14 por equipo, salvo Athletic, Rayo, Espanyol y Getafe con 13 (inferido comparando goles con la tabla oficial, que iba un partido atrás).
- Champions 2026/27: 5 por equipo (jornada 5 jugada; la 6 es el 8 y 9 de dic).
- Champions 2025/26: 8 fase de liga + 2 por cada ronda jugada (PSG 17, Atlético 16, Arsenal 15, Bayern y Real Madrid 14, ...). Detalle en construir_datos.py.
- Liga MX Apertura 2026: 17. Premier y LaLiga 2025/26: 38.

## Cómo actualizar
1. Abre los links, copia xG/xGA totales y los partidos jugados en `construir_datos.py`.
2. `python construir_datos.py` regenera `datos_ligas.json` y reinyecta los datos en `index.html`.
