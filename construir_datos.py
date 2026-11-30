#!/usr/bin/env python3
"""Genera datos_ligas.json (fuente unica de datos para Python y para el HTML).

Los xG/xGA son TOTALES de temporada tal como los muestra FotMob; el modelo los
divide entre los partidos jugados de cada equipo ("pj").
Para actualizar: editar los diccionarios de abajo y volver a correr
    python construir_datos.py
Eso regenera datos_ligas.json y reinyecta los datos en index.html.
"""
import json, re, sys
from pathlib import Path

# ----------------------------------------------------------------------------
# LIGA MX - base: Apertura 2026 completo (17 partidos). Torneo actual: Clausura
# 2027, todavia sin partidos.
# nombre: (xG, xGA)
# ----------------------------------------------------------------------------
MX_HIST = {
    "Toluca": (35.2, 25.2), "Cruz Azul": (35.1, 25.7), "CF America": (34.1, 27.5),
    "Necaxa": (31.9, 27.0), "Tijuana": (30.2, 22.6), "Monterrey": (29.7, 24.8),
    "Pachuca": (28.3, 29.5), "Chivas": (26.9, 21.4), "Leon": (26.3, 25.6),
    "Atlas": (26.2, 34.2), "Santos Laguna": (26.2, 28.5), "Queretaro FC": (25.6, 28.8),
    "Tigres": (25.3, 27.0), "Atlante": (23.4, 23.8), "Atletico de San Luis": (21.6, 26.5),
    "Pumas": (21.2, 25.6), "FC Juarez": (19.9, 32.4), "Puebla": (16.2, 27.1),
}
MX_HIST_PJ = 17

# ----------------------------------------------------------------------------
# PREMIER LEAGUE
# ----------------------------------------------------------------------------
PL_HIST = {  # 2025/26, 38 partidos
    "Manchester City": (71.6, 44.9), "Chelsea": (66.2, 52.0), "Manchester United": (65.6, 48.6),
    "Arsenal": (65.2, 28.1), "AFC Bournemouth": (61.8, 56.9), "Liverpool": (61.3, 47.6),
    "Brentford": (60.1, 54.4), "Crystal Palace": (58.4, 51.7), "Brighton & Hove Albion": (57.9, 49.3),
    "Newcastle United": (57.3, 50.8), "Leeds United": (54.4, 55.6), "Fulham": (48.4, 53.6),
    "Aston Villa": (48.3, 54.0), "Everton": (46.5, 56.4), "West Ham United": (46.5, 59.7),
    "Nottingham Forest": (45.9, 57.7), "Tottenham Hotspur": (40.0, 52.4), "Sunderland": (38.8, 54.3),
    "Wolverhampton Wanderers": (35.7, 59.4), "Burnley": (32.5, 74.9),
}
PL_ACT = {  # 2026/27, 12 partidos todos (verificado con goles de FotMob vs tabla)
    "Brighton & Hove Albion": (23.3, 16.4), "Manchester City": (23.0, 15.4), "AFC Bournemouth": (22.7, 14.8),
    "Liverpool": (21.7, 14.5), "Manchester United": (20.6, 24.6), "Brentford": (19.6, 17.4),
    "Arsenal": (19.6, 10.4), "Nottingham Forest": (19.1, 15.1), "Leeds United": (18.8, 13.8),
    "Aston Villa": (17.0, 19.7), "Fulham": (16.8, 17.6), "Crystal Palace": (16.6, 25.2),
    "Sunderland": (16.6, 18.8), "Tottenham Hotspur": (16.5, 13.2), "Chelsea": (15.8, 19.1),
    "Ipswich Town": (14.8, 24.3), "Everton": (14.8, 18.4), "Newcastle United": (14.2, 19.9),
    "Hull City": (12.6, 17.9), "Coventry City": (12.2, 19.7),
}
PL_ACT_PJ = {n: 12 for n in PL_ACT}
PL_HIST_PJ = {n: 38 for n in PL_HIST}

# ----------------------------------------------------------------------------
# LALIGA
# ----------------------------------------------------------------------------
LL_HIST = {  # 2025/26, 38 partidos
    "Barcelona": (86.7, 45.3), "Real Madrid": (77.9, 41.2), "Villarreal": (59.0, 46.2),
    "Atletico Madrid": (58.9, 49.0), "Real Betis": (55.6, 46.6), "Real Sociedad": (54.4, 57.7),
    "Rayo Vallecano": (53.2, 49.5), "Levante": (52.5, 60.7), "Athletic Club": (50.7, 42.2),
    "Celta Vigo": (49.5, 49.7), "Valencia": (49.2, 47.5), "Espanyol": (48.9, 55.3),
    "Girona": (48.2, 56.4), "Deportivo Alaves": (46.9, 47.6), "Osasuna": (46.0, 49.2),
    "Mallorca": (43.5, 62.6), "Elche": (42.6, 62.9), "Sevilla": (39.3, 57.2),
    "Real Oviedo": (35.8, 60.0), "Getafe": (30.6, 42.3),
}
LL_ACT = {  # 2026/27
    "Barcelona": (45.8, 14.9), "Real Madrid": (35.5, 14.2), "Atletico Madrid": (25.8, 14.9),
    "Villarreal": (25.5, 17.0), "Athletic Club": (22.7, 16.1), "Real Sociedad": (22.4, 24.3),
    "Racing Santander": (22.2, 32.2), "Real Betis": (21.4, 24.1), "Osasuna": (18.8, 19.9),
    "Deportivo Alaves": (18.7, 19.1), "Levante": (17.1, 26.2), "Rayo Vallecano": (17.1, 20.0),
    "Sevilla": (17.0, 17.9), "Celta Vigo": (16.1, 18.1), "Deportivo A Coruna": (15.9, 19.8),
    "Elche": (15.5, 23.3), "Malaga": (14.0, 25.5), "Valencia": (12.9, 20.2),
    "Espanyol": (13.6, 17.1), "Getafe": (9.3, 22.7),  # incluye Espanyol-Getafe 0-0 (xG 1.39 vs 0.43)
}
# Partidos: tabla oficial (Jornada 14) va un partido atrasada vs FotMob; se
# infirio comparando goles. 13 = Athletic y Rayo (partido pendiente); resto 14.
LL_ACT_PJ = {n: 14 for n in LL_ACT}
for _n in ("Athletic Club", "Rayo Vallecano"):
    LL_ACT_PJ[_n] = 13
LL_HIST_PJ = {n: 38 for n in LL_HIST}

# ----------------------------------------------------------------------------
# CHAMPIONS LEAGUE
# ----------------------------------------------------------------------------
UCL_HIST = {  # 2025/26 (todas las fases)
    "Bayern München": (38.1, 19.3), "Paris Saint-Germain": (33.4, 22.6), "Real Madrid": (31.1, 22.7),
    "Liverpool": (29.9, 11.4), "Arsenal": (29.2, 13.5), "Atlético Madrid": (28.3, 27.9),
    "Newcastle United": (26.0, 16.4), "Barcelona": (23.4, 15.8), "Atalanta": (21.9, 22.5),
    "Bodø/Glimt": (21.0, 28.9), "Inter": (20.2, 10.8), "Juventus": (19.6, 16.7),
    "Galatasaray": (18.6, 26.4), "Tottenham Hotspur": (18.4, 13.3), "Borussia Dortmund": (17.0, 14.2),
    "Manchester City": (16.9, 13.6), "Monaco": (16.9, 19.1), "Sporting CP": (16.6, 13.9),
    "Chelsea": (16.5, 11.2), "Bayer Leverkusen": (16.4, 16.4), "Club Brugge": (16.3, 21.7),
    "Benfica": (14.1, 12.2), "PSV Eindhoven": (12.0, 16.3), "FC København": (11.1, 16.8),
    "Qarabağ FK": (10.9, 27.6), "Napoli": (10.6, 12.8), "Olympiacos": (10.5, 15.1),
    "Union St.Gilloise": (10.5, 18.7), "Villarreal": (9.8, 12.5), "Athletic Club": (9.5, 10.8),
    "Slavia Prague": (9.4, 17.8), "Ajax": (9.3, 12.8), "Marseille": (8.7, 11.9),
    "Pafos FC": (7.1, 16.8), "Eintracht Frankfurt": (6.3, 18.0), "Kairat Almaty": (6.0, 23.5),
}
# Partidos 2025/26 por equipo (liga 8 + playoff 2 + octavos 2 + cuartos 2 + semis 2 + final 1)
UCL_HIST_PJ = {
    "Paris Saint-Germain": 17, "Atlético Madrid": 16, "Arsenal": 15,
    "Bayern München": 14, "Real Madrid": 14,
    "Liverpool": 12, "Barcelona": 12, "Sporting CP": 12, "Galatasaray": 12, "Atalanta": 12,
    "Newcastle United": 12, "Bodø/Glimt": 12, "Bayer Leverkusen": 12,
    "Manchester City": 10, "Tottenham Hotspur": 10, "Chelsea": 10, "Juventus": 10, "Benfica": 10,
    "Monaco": 10, "Borussia Dortmund": 10, "Qarabağ FK": 10, "Inter": 10, "Club Brugge": 10,
    "Olympiacos": 10,
}
for _n in UCL_HIST:
    UCL_HIST_PJ.setdefault(_n, 8)

UCL_ACT = {  # 2026/27 tras la jornada 5
    "Real Madrid": (15.5, 7.3), "Paris Saint-Germain": (14.2, 9.0), "Barcelona": (13.0, 6.5),
    "Como": (12.4, 4.5), "Arsenal": (11.8, 6.1), "Club Brugge": (11.3, 14.4),
    "Liverpool": (11.2, 7.6), "Manchester City": (11.2, 4.9), "Bayern München": (11.1, 5.7),
    "Inter": (11.0, 9.4), "Borussia Dortmund": (11.0, 7.6), "Sporting CP": (10.7, 6.5),
    "Aston Villa": (10.3, 6.3), "Roma": (9.3, 7.5), "Manchester United": (9.3, 8.5),
    "VfB Stuttgart": (9.2, 5.9), "LASK": (8.7, 9.9), "Slavia Prague": (8.3, 6.7),
    "PSV Eindhoven": (8.2, 10.5), "Real Betis": (7.9, 5.7), "Fenerbahçe": (7.9, 7.5),
    "RB Leipzig": (7.3, 10.8), "Lens": (7.3, 11.9), "FC Porto": (6.8, 8.4),
    "Sabah FK": (6.4, 16.1), "Atlético Madrid": (6.2, 6.6), "Villarreal": (6.1, 10.2),
    "Bodø/Glimt": (6.0, 5.9), "Lille": (5.7, 6.5), "Napoli": (5.6, 12.4),
    "AEK Athens": (5.6, 10.0), "Viking": (5.1, 11.7), "Shakhtar Donetsk": (4.8, 6.1),
    "Galatasaray": (4.5, 9.3), "Feyenoord": (3.7, 7.6), "Slovan Bratislava": (2.7, 15.9),
}
UCL_ACT_PJ = {n: 5 for n in UCL_ACT}

# ----------------------------------------------------------------------------
# CALENDARIO: (fecha AAAA-MM-DD, hora HH:MM en horario Ciudad de Mexico, local, visitante)
# Solo partidos por jugar. Los nombres deben coincidir con los de los datos.
# ----------------------------------------------------------------------------
UCL_J6 = [
    ("2026-12-08", "11:45", "Viking", "Feyenoord"), ("2026-12-08", "11:45", "Villarreal", "Sabah FK"),
    ("2026-12-08", "14:00", "AEK Athens", "Galatasaray"), ("2026-12-08", "14:00", "Aston Villa", "Paris Saint-Germain"),
    ("2026-12-08", "14:00", "Barcelona", "Manchester City"), ("2026-12-08", "14:00", "Bayern München", "Slavia Prague"),
    ("2026-12-08", "14:00", "Manchester United", "RB Leipzig"), ("2026-12-08", "14:00", "Roma", "Sporting CP"),
    ("2026-12-08", "14:00", "Napoli", "Club Brugge"),
    ("2026-12-09", "11:45", "Real Betis", "Como"), ("2026-12-09", "11:45", "Slovan Bratislava", "Shakhtar Donetsk"),
    ("2026-12-09", "14:00", "Arsenal", "Real Madrid"), ("2026-12-09", "14:00", "Borussia Dortmund", "Inter"),
    ("2026-12-09", "14:00", "LASK", "Fenerbahçe"), ("2026-12-09", "14:00", "Lens", "Bodø/Glimt"),
    ("2026-12-09", "14:00", "Liverpool", "FC Porto"), ("2026-12-09", "14:00", "PSV Eindhoven", "Atlético Madrid"),
    ("2026-12-09", "14:00", "VfB Stuttgart", "Lille"),
]
PL_J13 = [
    ("2026-12-01", "14:00", "Coventry City", "Ipswich Town"),
    ("2026-12-02", "13:30", "Chelsea", "Crystal Palace"), ("2026-12-02", "13:30", "Hull City", "Nottingham Forest"),
    ("2026-12-02", "13:30", "Liverpool", "Sunderland"), ("2026-12-02", "13:30", "Manchester City", "Leeds United"),
    ("2026-12-02", "14:15", "AFC Bournemouth", "Brighton & Hove Albion"), ("2026-12-02", "14:15", "Aston Villa", "Everton"),
    ("2026-12-02", "14:15", "Brentford", "Arsenal"), ("2026-12-02", "14:15", "Newcastle United", "Manchester United"),
    ("2026-12-03", "14:00", "Tottenham Hotspur", "Fulham"),
]
LL_J14 = [  # 5to elemento opcional: etiqueta de jornada propia (si no, usa la de la liga)
    ("2026-12-02", "12:00", "Real Sociedad", "Real Madrid", "Jornada 23 (pendiente)"),
    ("2026-12-02", "14:30", "Barcelona", "Atletico Madrid", "Jornada 23 (pendiente)"),
    ("2026-12-04", "14:00", "Deportivo Alaves", "Espanyol"),
    ("2026-12-05", "07:00", "Racing Santander", "Deportivo A Coruna"),
    ("2026-12-05", "09:15", "Rayo Vallecano", "Levante"),
    ("2026-12-05", "11:30", "Villarreal", "Real Sociedad"),
    ("2026-12-05", "14:00", "Barcelona", "Celta Vigo"),
    ("2026-12-06", "07:00", "Osasuna", "Elche"),
    ("2026-12-06", "09:15", "Athletic Club", "Real Madrid"),
    ("2026-12-06", "11:30", "Getafe", "Valencia"),
    ("2026-12-06", "14:00", "Atletico Madrid", "Real Betis"),
]
MX_LIGUILLA = [  # semifinales del Apertura 2026
    ("2026-12-01", "18:00", "Monterrey", "Chivas"), ("2026-12-01", "18:00", "Toluca", "Cruz Azul"),
    ("2026-12-04", "18:00", "Chivas", "Monterrey"), ("2026-12-04", "18:00", "Cruz Azul", "Toluca"),
]


def _liga(clave, nombre, eyebrow, hist_et, act_et, hist, hist_pj, act, act_pj, aviso, tema, cruces=None, nota="", jornada=""):
    def pack(d, pj):
        out = {}
        for n, (xg, xga) in d.items():
            out[n] = {"xg": xg, "xga": xga, "pj": pj[n] if isinstance(pj, dict) else pj}
        return out
    return {
        "clave": clave, "nombre": nombre, "eyebrow": eyebrow,
        "histEtiqueta": hist_et, "actualEtiqueta": act_et,
        "hist": pack(hist, hist_pj), "actual": pack(act, act_pj),
        "avisoSinHist": aviso, "tema": tema, "nota": nota,
        "partidos": [{"f": c[0], "h": c[1], "l": c[2], "v": c[3], "j": (c[4] if len(c) > 4 else jornada)} for c in (cruces or [])],
    }


def construir():
    ligas = {
        "mx": _liga(
            "mx", "Liga MX", "Liga MX · próximo torneo: Clausura 2027", "Apertura 2026", "Clausura 2027",
            MX_HIST, MX_HIST_PJ, {}, {},
            "Se usó el promedio de la liga como sustituto.", "mx", cruces=MX_LIGUILLA, jornada="Semifinal",
            nota="El Clausura 2027 aún no empieza: el modelo usa 100% el Apertura 2026. "
                 "Al jugarse la jornada 1, agrega los totales en 'actual' (construir_datos.py)."),
        "laliga": _liga(
            "laliga", "LaLiga", "LaLiga · 2026/2027", "LaLiga 2025/26", "LaLiga 2026/27",
            LL_HIST, LL_HIST_PJ, LL_ACT, LL_ACT_PJ,
            "Se usó el promedio de la liga como sustituto (equipo ascendido).", "laliga",
            nota="Partidos jugados: 13-14 por equipo (inferidos al comparar goles de FotMob con la tabla oficial).",
            cruces=LL_J14, jornada="Jornada 15"),
        "premier": _liga(
            "premier", "Premier League", "Premier League · 2026/2027", "Premier 2025/26", "Premier 2026/27",
            PL_HIST, PL_HIST_PJ, PL_ACT, PL_ACT_PJ,
            "Se usó el promedio de la liga como sustituto (equipo ascendido).", "premier",
            cruces=PL_J13, jornada="Jornada 13"),
        "uefa": _liga(
            "uefa", "UEFA", "UEFA · Champions League 2026/2027", "Champions 2025/26", "Champions 2026/27",
            UCL_HIST, UCL_HIST_PJ, UCL_ACT, UCL_ACT_PJ,
            "Se usó el promedio de la competición como sustituto; su perfil depende solo de los 5 partidos actuales.", "uefa", cruces=UCL_J6, jornada="Jornada 6",
            nota="El xG de la Champions no se ajusta por fuerza de liga: no hay datos domésticos de todas las ligas "
                 "para hacerlo sin inventar multiplicadores."),
    }
    return ligas


def validar(ligas):
    for k, l in ligas.items():
        h, a = set(l["hist"]), set(l["actual"])
        if a:
            print(f"[{k}] equipos actual={len(a)} hist={len(h)} sin historial={sorted(a - h)}")
        else:
            print(f"[{k}] equipos hist={len(h)} (sin torneo actual)")
        for c in l["partidos"]:
            for t in (c["l"], c["v"]):
                assert t in (a or h), f"Partido con equipo desconocido en {k}: {t}"
    return True


def inyectar_en_html(ligas, ruta_html):
    txt = Path(ruta_html).read_text(encoding="utf-8")
    bloque = "const LIGAS = " + json.dumps(ligas, ensure_ascii=False, indent=2) + ";"
    nuevo, n = re.subn(r"/\* DATOS_INICIO \*/.*?/\* DATOS_FIN \*/",
                       lambda m: "/* DATOS_INICIO */\n" + bloque + "\n    /* DATOS_FIN */", txt, flags=re.S)
    if n != 1:
        sys.exit("No encontre los marcadores DATOS_INICIO/DATOS_FIN en index.html")
    Path(ruta_html).write_text(nuevo, encoding="utf-8")


if __name__ == "__main__":
    ligas = construir()
    validar(ligas)
    Path("datos_ligas.json").write_text(json.dumps(ligas, ensure_ascii=False, indent=2), encoding="utf-8")
    print("datos_ligas.json escrito")
    if Path("index.html").exists() and "DATOS_INICIO" in Path("index.html").read_text(encoding="utf-8"):
        inyectar_en_html(ligas, "index.html")
        print("index.html actualizado")
