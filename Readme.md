# Modelo Poisson: predictor de partidos con xG/xGA

Proyecto personal de **hobby**. Calcula probabilidades de partidos de Liga MX, LaLiga, Premier League y Champions League a partir del xG (goles esperados a favor) y xGA (goles esperados en contra) de cada equipo. Lo uso con un grupo cerrado de amigos para apuestas casuales entre nosotros.

> ## Aviso importante
> - **No vendo pronósticos, no promociono casas de apuestas y no invito a nadie a apostar.** Es una herramienta de estadística hecha por diversión y para practicar programación.
> - **Nada de lo que muestra es una predicción segura ni una recomendación de apuesta.** Es un modelo simple: se equivoca, y las casas de apuestas tienen ventaja matemática a largo plazo.
> - **Apostar puede causar ludopatía** (adicción al juego) y problemas económicos, familiares y de salud mental. Apuesta solo dinero que puedas perder sin consecuencias, ponte límites y no persigas pérdidas. Si sientes que pierdes el control, busca ayuda profesional o un grupo de apoyo en tu país.
> - **En algunos países, estados o regiones apostar puede estar prohibido o restringido**, y hay edad mínima. Es responsabilidad de cada persona conocer y cumplir las leyes de donde vive.
> - Si el repositorio se usa para otra cosa que no sea aprender o jugar casualmente, es bajo tu propia responsabilidad.

## Qué hace

1. Toma el xG/xGA por partido de cada equipo en la temporada pasada (histórico) y en la actual.
2. Los mezcla con una **regresión a la media ponderada**: el peso del torneo actual es `n / (n + 8)`, donde `n` son los partidos jugados de ese equipo. Con pocos partidos pesa más el histórico; con más partidos, el torneo actual.
3. Calcula los goles esperados de cada equipo con un **modelo de Poisson**, con ventaja de local (×1.10 / ×0.92) y el **ajuste Dixon-Coles** para marcadores bajos.
4. Muestra: 1X2, doble oportunidad, empate no apuesta, ambos anotan, Over/Under 1.5 a 4.5, líneas enteras con apuesta anulada, top 3 marcadores, y el valor esperado (EV) si escribes las cuotas de la casa.

## Cómo usarlo

**En el navegador:** abre `index.html`. Elige liga arriba (Liga MX, LaLiga, Premier, UEFA o Calendario), escoge el partido y lee el análisis. Se puede subir tal cual a GitHub Pages porque es un solo archivo sin servidor.

**En la terminal:**

```bash
python LigaMXClaude.py --listar
python PremierClaude.py --local "Arsenal" --visita "Manchester City"
python UEFAClaude.py --cruces          # analiza todos los partidos del calendario cargado
python LaLigaClaude.py --local Barcelona --visita "Real Madrid" --cuota-local 1.9
```

Solo usa la librería estándar de Python 3.

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `index.html` | La página completa (datos incluidos). |
| `construir_datos.py` | **Aquí se editan los datos.** Genera `datos_ligas.json` y los inyecta en `index.html`. |
| `datos_ligas.json` | Datos ya procesados que lee Python. |
| `modelo_comun.py` | Motor del modelo en Python (mismos números que el HTML). |
| `LigaMXClaude.py`, `LaLigaClaude.py`, `PremierClaude.py`, `UEFAClaude.py` | Un archivo corto por liga. |
| `FUENTES_DATOS.md` | Links de FotMob con el xG/xGA de cada liga y temporada. |

## Cómo actualizar los datos

1. Abre los links de `FUENTES_DATOS.md` y copia los totales de xG y xGA de cada equipo.
2. Pégalos en `construir_datos.py` junto con los partidos jugados de cada equipo (FotMob no los muestra).
3. Agrega los partidos próximos en las listas del calendario (fecha, hora en hora de Ciudad de México, local, visitante).
4. Ejecuta `python construir_datos.py`.

## Limitaciones conocidas

- Los datos de xG se capturan **a mano** desde FotMob; no hay conexión automática. Revisa algunos equipos contra la fuente antes de confiar en ellos.
- El valor ρ de Dixon-Coles (-0.11) es una referencia de la literatura, **no está calibrado** con estas ligas.
- En LaLiga los partidos jugados se infirieron comparando goles de FotMob con la tabla oficial.
- En la Champions el xG **no se ajusta por la fuerza de cada liga**, y muchos equipos tienen solo 5 partidos de muestra o ningún historial en la competición (la página lo advierte).
- El modelo no sabe de lesiones, alineaciones, calendario, clima ni motivación.

## Fuentes

Estadísticas de xG/xGA: [FotMob](https://www.fotmob.com). Este proyecto no está afiliado a FotMob ni a ninguna liga o casa de apuestas.
