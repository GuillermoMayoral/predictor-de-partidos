#!/usr/bin/env python3
"""Motor compartido del predictor (xG/xGA ponderado + Poisson + Dixon-Coles).

Lee los datos de datos_ligas.json (generado por construir_datos.py) y expone
una CLI por liga. Los archivos LigaMXClaude.py, LaLigaClaude.py,
PremierClaude.py y UEFAClaude.py solo llaman a main("<clave>").
Debe dar los mismos numeros que index.html.
"""
import argparse, json, math, unicodedata
from pathlib import Path

K_BAYESIANO = 8
VENTAJA_LOCAL = 1.10
FACTOR_VISITA = 0.92
RHO_DIXON_COLES = -0.11   # valor de referencia de la literatura, no calibrado
LINEAS_OU = [1.5, 2.5, 3.5, 4.5]
LINEAS_ASIATICAS = [1, 2, 3, 4]


def cargar_liga(clave):
    ruta = Path(__file__).with_name("datos_ligas.json")
    return json.loads(ruta.read_text(encoding="utf-8"))[clave]


def calcular_pesos(n, k=K_BAYESIANO):
    peso_actual = n / (n + k)
    return 1 - peso_actual, peso_actual


def construir_equipos(liga):
    hist, act = liga["hist"], liga["actual"]
    activos = list(act) if act else list(hist)
    con_hist = [n for n in activos if n in hist]
    prom_xg = sum(hist[n]["xg"] / hist[n]["pj"] for n in con_hist) / len(con_hist)
    prom_xga = sum(hist[n]["xga"] / hist[n]["pj"] for n in con_hist) / len(con_hist)
    equipos = {}
    for nombre in sorted(activos):
        h, a = hist.get(nombre), act.get(nombre)
        h_xg = h["xg"] / h["pj"] if h else prom_xg
        h_xga = h["xga"] / h["pj"] if h else prom_xga
        n_act = a["pj"] if a else 0
        p_hist, p_act = calcular_pesos(n_act)
        a_xg = a["xg"] / a["pj"] if a else h_xg
        a_xga = a["xga"] / a["pj"] if a else h_xga
        equipos[nombre] = {
            "nombre": nombre, "sin_historial": h is None, "n_actual": n_act, "peso_actual": p_act,
            "xg_pond": p_hist * h_xg + p_act * a_xg, "xga_pond": p_hist * h_xga + p_act * a_xga,
        }
    promedio = sum(e["xg_pond"] for e in equipos.values()) / len(equipos)
    return equipos, promedio


def _norm(t):
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def buscar_equipo(equipos, consulta):
    q = _norm(consulta)
    for n in equipos:
        if _norm(n) == q:
            return n
    cand = [n for n in equipos if q in _norm(n)]
    if cand:
        if len(cand) > 1:
            print(f"'{consulta}' es ambiguo ({cand}); se uso {cand[0]}")
        return cand[0]
    return None


def poisson_pmf(k, lam):
    return (1.0 if k == 0 else 0.0) if lam <= 0 else math.exp(-lam) * lam ** k / math.factorial(k)


def _tau(x, y, lam, mu, rho):
    if x == 0 and y == 0: return 1 - lam * mu * rho
    if x == 0 and y == 1: return 1 + lam * rho
    if x == 1 and y == 0: return 1 + mu * rho
    if x == 1 and y == 1: return 1 - rho
    return 1.0


def matriz_marcadores(lam, mu, max_goles=9, rho=RHO_DIXON_COLES):
    m = [[poisson_pmf(i, lam) * poisson_pmf(j, mu) * _tau(i, j, lam, mu, rho)
          for j in range(max_goles + 1)] for i in range(max_goles + 1)]
    tot = sum(sum(f) for f in m)
    return [[v / tot for v in f] for f in m]


def analizar(local, visita, promedio, rho=RHO_DIXON_COLES):
    lam = local["xg_pond"] * visita["xga_pond"] / promedio * VENTAJA_LOCAL
    mu = visita["xg_pond"] * local["xga_pond"] / promedio * FACTOR_VISITA
    m = matriz_marcadores(lam, mu, rho=rho)
    n = len(m)
    p_l = sum(m[i][j] for i in range(n) for j in range(n) if i > j)
    p_e = sum(m[i][i] for i in range(n))
    p_v = sum(m[i][j] for i in range(n) for j in range(n) if i < j)
    btts = sum(m[i][j] for i in range(1, n) for j in range(1, n))
    ou = {l: sum(m[i][j] for i in range(n) for j in range(n) if i + j > l) for l in LINEAS_OU}
    asi = {}
    for l in LINEAS_ASIATICAS:
        over = sum(m[i][j] for i in range(n) for j in range(n) if i + j > l)
        push = sum(m[i][j] for i in range(n) for j in range(n) if i + j == l)
        asi[l] = (over, push, 1 - over - push)
    top = sorted(((i, j, m[i][j]) for i in range(n) for j in range(n)), key=lambda t: -t[2])[:3]
    return dict(lam=lam, mu=mu, p_l=p_l, p_e=p_e, p_v=p_v, btts_si=btts, btts_no=1 - btts, ou=ou, asi=asi, top=top)


def ev(prob, cuota):
    return prob * cuota - 1


def _pct(x): return f"{x * 100:5.1f}%"


def reporte(liga, local, visita, promedio, cuotas=None, rho=RHO_DIXON_COLES):
    cuotas = cuotas or {}
    a = analizar(local, visita, promedio, rho)

    def con_ev(p, k):
        c = cuotas.get(k)
        return f"   (cuota {c:.2f}, EV {ev(p, c) * 100:+.1f}%)" if c else ""
    print("=" * 66)
    print(f"  {local['nombre']}  vs  {visita['nombre']}   [{liga['nombre']}]")
    print("=" * 66)
    for t in (local, visita):
        if t["sin_historial"]:
            print(f"  ⚠ {t['nombre']}: sin historial ({liga['histEtiqueta']}). {liga['avisoSinHist']}")
        if 0 < t["n_actual"] <= 6:
            print(f"  ⚠ {t['nombre']}: muestra actual pequeña ({t['n_actual']} partidos).")
    print(f"  xG/xGA ponderado por partido ({liga['histEtiqueta']} + {liga['actualEtiqueta']}, bayesiano K={K_BAYESIANO}):")
    for t in (local, visita):
        print(f"    {t['nombre']:<24} xG={t['xg_pond']:.2f}   xGA={t['xga_pond']:.2f}   (peso actual {t['peso_actual'] * 100:.0f}%)")
    print(f"  Goles esperados: {local['nombre']} {a['lam']:.2f} - {a['mu']:.2f} {visita['nombre']}   (total {a['lam'] + a['mu']:.2f})")
    print("-" * 66)
    print(f"  1X2  Gana {local['nombre']}: {_pct(a['p_l'])}{con_ev(a['p_l'], 'local')}")
    print(f"       Empate: {_pct(a['p_e'])}{con_ev(a['p_e'], 'empate')}")
    print(f"       Gana {visita['nombre']}: {_pct(a['p_v'])}{con_ev(a['p_v'], 'visita')}")
    print(f"  Doble oportunidad  1X {_pct(a['p_l'] + a['p_e'])}  12 {_pct(a['p_l'] + a['p_v'])}  X2 {_pct(a['p_e'] + a['p_v'])}")
    sd = 1 - a["p_e"]
    print(f"  Empate no apuesta  {local['nombre']} {_pct(a['p_l'] / sd)}  |  {visita['nombre']} {_pct(a['p_v'] / sd)}")
    print(f"  BTTS  Sí {_pct(a['btts_si'])}{con_ev(a['btts_si'], 'btts_si')}   No {_pct(a['btts_no'])}{con_ev(a['btts_no'], 'btts_no')}")
    print("  Over/Under   " + "  ".join(f"{l}: O {_pct(a['ou'][l])} / U {_pct(1 - a['ou'][l])}" for l in LINEAS_OU[:2]))
    print("               " + "  ".join(f"{l}: O {_pct(a['ou'][l])} / U {_pct(1 - a['ou'][l])}" for l in LINEAS_OU[2:]))
    print("  Línea entera (Over / Anulada / Under):")
    for l, (o, p, u) in a["asi"].items():
        print(f"     {l}: {_pct(o)} / {_pct(p)} / {_pct(u)}")
    print("  Top 3 marcadores: " + "   ".join(f"{i}-{j} ({p * 100:.1f}%)" for i, j, p in a["top"]))
    print()


def main(clave):
    liga = cargar_liga(clave)
    equipos, promedio = construir_equipos(liga)
    p = argparse.ArgumentParser(description=f"Predictor {liga['nombre']} - xG/xGA ponderado")
    p.add_argument("--local"); p.add_argument("--visita")
    p.add_argument("--listar", action="store_true", help="lista los equipos")
    p.add_argument("--cruces", action="store_true", help="analiza los partidos del calendario precargado")
    for k in ("local", "empate", "visita", "btts-si", "btts-no"):
        p.add_argument(f"--cuota-{k}", type=float)
    p.add_argument("--rho", type=float, default=RHO_DIXON_COLES)
    a = p.parse_args()
    if liga.get("nota"):
        print("Nota:", liga["nota"], "\n")
    if a.listar:
        print("\n".join(equipos)); return
    if a.cruces:
        for c in sorted(liga["partidos"], key=lambda c: (c["f"], c["h"])):
            print(f"### {c['f']} {c['h']} · {c['j']}")
            reporte(liga, equipos[c["l"]], equipos[c["v"]], promedio, rho=a.rho)
        return
    nl = a.local or input("Equipo local: ")
    nv = a.visita or input("Equipo visitante: ")
    l, v = buscar_equipo(equipos, nl), buscar_equipo(equipos, nv)
    if not l or not v or l == v:
        print("Equipo no encontrado o iguales. Usa --listar."); return
    cuotas = {"local": a.cuota_local, "empate": a.cuota_empate, "visita": a.cuota_visita,
              "btts_si": a.cuota_btts_si, "btts_no": a.cuota_btts_no}
    reporte(liga, equipos[l], equipos[v], promedio, {k: c for k, c in cuotas.items() if c}, a.rho)
