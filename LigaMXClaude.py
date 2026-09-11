#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Predictor Liga MX - Regresion a la Media Ponderada (xG / xGA)
================================================================
Version autocontenida: sin scraping, sin FotMob, sin navegador. Los
datos de xG/xGA se cargaron a mano desde las capturas de la app de
FotMob (Clausura 2025/2026 completo + Apertura 2026/2027).

Metodologia
-----------
    xG_ponderado  = peso_hist * xG_promedio(Clausura pasado, por partido)  + peso_actual * xG_promedio(Apertura actual, por partido)
    xGA_ponderado = peso_hist * xGA_promedio(Clausura pasado, por partido) + peso_actual * xGA_promedio(Apertura actual, por partido)

peso_hist / peso_actual YA NO son fijos en 70/30: se calculan con
encogimiento bayesiano segun cuantos partidos lleva jugados el torneo
actual (peso_actual = n / (n + K), ver calcular_pesos). Con pocos
partidos el modelo confia mas en el Clausura; a medida que se acumulan
jornadas migra solo, sin tener que decidir el numero cada semana.

El Clausura pasado se dividio entre 17 partidos jugados. El Apertura
actual se divide entre PARTIDOS_JUGADOS_ACTUAL.

Con el xG/xGA ponderado de cada equipo se arma un modelo de Poisson,
con el ajuste de Dixon-Coles aplicado a los 4 marcadores bajos (0-0,
1-0, 0-1, 1-1) para corregir la correlacion que existe ahi entre goles
del local y de la visita (ver RHO_DIXON_COLES):

    goles_esperados_local  = (xG_pond_local  * xGA_pond_visita / promedio_liga) * ventaja_local
    goles_esperados_visita = (xG_pond_visita * xGA_pond_local  / promedio_liga) * factor_visita

Y con esos dos "lambda" de Poisson (ya con el ajuste Dixon-Coles) se
calculan:
    - Probabilidad de gol individual esperado por equipo
    - 1X2 (gana local / empate / gana visita)
    - Ambos anotan (BTTS) si / no
    - Tabla de Over/Under de 1.5 a 4.5
    - Top 3 marcadores mas probables
    - EV (valor esperado) de cada mercado si le pasas la cuota de la casa

Actualizar los datos
---------------------
Cuando se juegue otra jornada, actualiza los diccionarios XG_APERTURA_ACTUAL
y XGA_APERTURA_ACTUAL de abajo con los xG/xGA acumulados de FotMob, y
cambia PARTIDOS_JUGADOS_ACTUAL al numero de jornadas ya jugadas (para
que se siga dividiendo bien y quede en "por partido"). El peso
historico/actual se recalcula solo -- no hace falta tocarlo a mano.

Uso
---
    python liga_mx_predictor.py                 # modo interactivo, te pregunta los equipos
    python liga_mx_predictor.py --local "Cruz Azul" --visita "Toluca"
    python liga_mx_predictor.py --listar         # ver los nombres de equipo validos

    # Con cuotas de la casa de apuestas, para ver el EV de cada mercado:
    python liga_mx_predictor.py --local "Cruz Azul" --visita "Toluca" \\
        --cuota-local 1.85 --cuota-empate 3.40 --cuota-visita 4.20

    # Desactivar el ajuste Dixon-Coles (comparar contra Poisson puro):
    python liga_mx_predictor.py --local "Cruz Azul" --visita "Toluca" --rho 0
"""

import argparse
import math
import sys
import unicodedata

# ======================================================================
# 1) DATOS (cargados a mano desde las capturas de FotMob)
# ======================================================================

PARTIDOS_JUGADOS_CLAUSURA = 17   # Clausura 2025/2026, torneo completo
PARTIDOS_JUGADOS_ACTUAL = 7      # Apertura 2026/2027, jornadas jugadas CON DATOS DE xG/xGA cargados abajo

# --- Peso historico vs actual: encogimiento bayesiano dinamico ---
# En vez de un 70/30 fijo, el peso del torneo actual crece solo a medida
# que se juegan mas jornadas: peso_actual = n / (n + K). Con pocos
# partidos el modelo sigue confiando fuerte en el Clausura pasado (su
# "identidad" real); con mas partidos, migra hacia el torneo actual sin
# que haya que estar decidiendo el numero a mano cada semana.
#   Ejemplo: K=8, n=7 (Jornada 7) -> peso_actual = 7/15 = 46.7% -- ya
#   casi 50/50, el modelo empieza a confiar tanto en lo que va del
#   Apertura como en el Clausura pasado.
K_BAYESIANO = 8


def calcular_pesos(partidos_jugados: int, k: int = K_BAYESIANO):
    peso_actual = partidos_jugados / (partidos_jugados + k)
    peso_historico = 1.0 - peso_actual
    return peso_historico, peso_actual


PESO_HISTORICO, PESO_ACTUAL = calcular_pesos(PARTIDOS_JUGADOS_ACTUAL)

# --- Clausura 2025/2026 (torneo completo, TOTALES a dividir entre 17) ---
XG_CLAUSURA_TOTAL = {
    "Chivas": 40.0, "Cruz Azul": 35.1, "Toluca": 32.5, "Pumas": 30.3, "CF America": 26.8,
    "FC Juarez": 26.4, "Queretaro FC": 25.7, "Tigres": 25.0, "Pachuca": 24.1, "Monterrey": 23.9,
    "Santos Laguna": 22.2, "Leon": 20.1, "Atlas": 20.1, "Atletico de San Luis": 20.0,
    "Mazatlan FC": 19.4, "Puebla": 17.9, "Tijuana": 17.3, "Necaxa": 16.5,
}
XGA_CLAUSURA_TOTAL = {
    "Tigres": 17.5, "CF America": 18.8, "Chivas": 20.6, "Toluca": 21.2, "Monterrey": 22.6,
    "Pachuca": 22.9, "Cruz Azul": 23.6, "Atletico de San Luis": 23.6, "Atlas": 23.9,
    "Necaxa": 24.0, "FC Juarez": 24.1, "Queretaro FC": 24.2, "Leon": 24.6, "Tijuana": 27.9,
    "Santos Laguna": 28.6, "Puebla": 29.6, "Mazatlan FC": 29.8, "Pumas": 35.7,
}

# --- Apertura 2026/2027 (torneo actual, TOTALES acumulados a dividir entre PARTIDOS_JUGADOS_ACTUAL) ---
XG_APERTURA_ACTUAL = {
    "Necaxa": 13.6, "Cruz Azul": 13.5, "Tigres": 12.1, "Chivas": 11.4, "Monterrey": 11.2,
    "Toluca": 10.6, "Tijuana": 10.2, "Queretaro FC": 10.0, "CF America": 9.8, "Pachuca": 9.5,
    "Leon": 8.9, "Atlante": 8.7, "Atlas": 7.9, "Atletico de San Luis": 7.9, "Santos Laguna": 7.7,
    "Pumas": 7.3, "Puebla": 7.2, "FC Juarez": 4.3,
}
XGA_APERTURA_ACTUAL = {
    "Toluca": 5.7, "Tijuana": 6.1, "Chivas": 6.9, "CF America": 7.3, "Puebla": 8.1,
    "Cruz Azul": 8.6, "Monterrey": 8.7, "Queretaro FC": 9.1, "Pumas": 9.2, "Necaxa": 9.9,
    "Leon": 10.1, "Santos Laguna": 10.6, "Atletico de San Luis": 10.6, "Pachuca": 11.0,
    "Tigres": 11.0, "Atlas": 11.9, "Atlante": 11.9, "FC Juarez": 15.1,
}

# Ajustes de localia (tipico en modelos de goles esperados: el local
# rinde ~10% mas de lo esperado, el visitante ~8% menos).
VENTAJA_LOCAL = 1.10
FACTOR_VISITA = 0.92

# Ajuste Dixon-Coles: el modelo de Poisson puro asume que los goles del
# local y de la visita son independientes, pero en partidos reales hay
# una correlacion leve en marcadores bajos (0-0, 1-0, 0-1, 1-1) -- por
# manejo de tiempo, cambios tacticos cuando alguien va arriba, etc.
# RHO_DIXON_COLES es un valor DE REFERENCIA de la literatura (Dixon &
# Coles, 1997), no esta calibrado especificamente con datos historicos
# de Liga MX partido-por-partido -- si en algun momento conseguimos esos
# datos, se puede ajustar este numero por maxima verosimilitud.
RHO_DIXON_COLES = -0.11


# ======================================================================
# 2) PREPARACION DE DATOS: xG/xGA ponderados por equipo
# ======================================================================

def _normalizar(texto: str) -> str:
    texto = texto.strip().lower()
    texto = "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")
    return texto


def construir_equipos():
    """Devuelve {nombre_equipo: StatsEquipo} con el xG/xGA ya ponderado,
    y el promedio de liga (necesario para normalizar el modelo Poisson)."""
    xg_hist = {k: v / PARTIDOS_JUGADOS_CLAUSURA for k, v in XG_CLAUSURA_TOTAL.items()}
    xga_hist = {k: v / PARTIDOS_JUGADOS_CLAUSURA for k, v in XGA_CLAUSURA_TOTAL.items()}
    xg_actual = {k: v / PARTIDOS_JUGADOS_ACTUAL for k, v in XG_APERTURA_ACTUAL.items()}
    xga_actual = {k: v / PARTIDOS_JUGADOS_ACTUAL for k, v in XGA_APERTURA_ACTUAL.items()}

    prom_liga_xg_hist = sum(xg_hist.values()) / len(xg_hist)
    prom_liga_xga_hist = sum(xga_hist.values()) / len(xga_hist)

    equipos = {}
    for nombre in sorted(set(xg_actual) | set(xga_actual)):
        sin_historial = nombre not in xg_hist
        h_xg = xg_hist.get(nombre, prom_liga_xg_hist)
        h_xga = xga_hist.get(nombre, prom_liga_xga_hist)
        a_xg = xg_actual.get(nombre, prom_liga_xg_hist)
        a_xga = xga_actual.get(nombre, prom_liga_xga_hist)

        xg_pond = PESO_HISTORICO * h_xg + PESO_ACTUAL * a_xg
        xga_pond = PESO_HISTORICO * h_xga + PESO_ACTUAL * a_xga
        equipos[nombre] = {
            "nombre": nombre,
            "xg_pond": xg_pond,
            "xga_pond": xga_pond,
            "sin_historial": sin_historial,
        }

    promedio_liga = sum(e["xg_pond"] for e in equipos.values()) / len(equipos)
    return equipos, promedio_liga


def buscar_equipo(equipos: dict, consulta: str):
    """Busca un equipo por nombre, tolerando mayusculas/acentos y
    coincidencias parciales (ej 'america' -> 'CF America')."""
    q = _normalizar(consulta)
    # match exacto normalizado
    for nombre in equipos:
        if _normalizar(nombre) == q:
            return nombre
    # match parcial
    candidatos = [nombre for nombre in equipos if q in _normalizar(nombre)]
    if len(candidatos) == 1:
        return candidatos[0]
    if len(candidatos) > 1:
        print(f"'{consulta}' es ambiguo, matchea: {candidatos}. Se uso el primero: {candidatos[0]}")
        return candidatos[0]
    return None


# ======================================================================
# 3) MOTOR DE PROBABILIDADES (modelo de Poisson)
# ======================================================================

def poisson_pmf(k: int, lam: float) -> float:
    if lam <= 0:
        return 1.0 if k == 0 else 0.0
    return math.exp(-lam) * lam ** k / math.factorial(k)


def _tau_dixon_coles(x: int, y: int, lam: float, mu: float, rho: float) -> float:
    """Factor de correlacion de Dixon-Coles para los 4 marcadores bajos
    donde el supuesto de independencia de Poisson falla mas seguido."""
    if x == 0 and y == 0:
        return 1.0 - (lam * mu * rho)
    if x == 0 and y == 1:
        return 1.0 + (lam * rho)
    if x == 1 and y == 0:
        return 1.0 + (mu * rho)
    if x == 1 and y == 1:
        return 1.0 - rho
    return 1.0


def matriz_marcadores(lambda_local: float, lambda_visita: float, max_goles: int = 9,
                       rho: float = None):
    if rho is None:
        rho = RHO_DIXON_COLES
    matriz = [
        [poisson_pmf(i, lambda_local) * poisson_pmf(j, lambda_visita) for j in range(max_goles + 1)]
        for i in range(max_goles + 1)
    ]
    if rho:
        for i in (0, 1):
            for j in (0, 1):
                matriz[i][j] *= _tau_dixon_coles(i, j, lambda_local, lambda_visita, rho)
        # El tau puede correr la suma total lejos de 1.0 cuando rho es un
        # valor de referencia (no calibrado por maxima verosimilitud para
        # esta liga en particular) -- renormalizamos para que las
        # probabilidades sigan sumando 100%.
        total = sum(sum(fila) for fila in matriz)
        matriz = [[celda / total for celda in fila] for fila in matriz]
    return matriz


def probabilidades_1x2(matriz):
    n = len(matriz)
    p_local = sum(matriz[i][j] for i in range(n) for j in range(n) if i > j)
    p_empate = sum(matriz[i][i] for i in range(n))
    p_visita = sum(matriz[i][j] for i in range(n) for j in range(n) if i < j)
    return p_local, p_empate, p_visita


def probabilidad_btts(matriz):
    """Ambos anotan (Both Teams To Score): P(local>=1 y visita>=1)."""
    n = len(matriz)
    p_ambos_si = sum(matriz[i][j] for i in range(1, n) for j in range(1, n))
    return p_ambos_si, 1.0 - p_ambos_si


def probabilidades_over_under(matriz, linea: float):
    n = len(matriz)
    p_under = sum(matriz[i][j] for i in range(n) for j in range(n) if (i + j) < linea)
    p_over = 1.0 - p_under
    return p_over, p_under


def top_marcadores(matriz, top_n: int = 3):
    n = len(matriz)
    todos = [(i, j, matriz[i][j]) for i in range(n) for j in range(n)]
    todos.sort(key=lambda x: x[2], reverse=True)
    return todos[:top_n]


def calcular_ev(probabilidad: float, cuota_decimal: float) -> float:
    """Valor esperado por cada $1 apostado, con la cuota en formato
    decimal (ej 2.10 = devuelve 2.10 por cada 1 apostado, capital
    incluido). EV > 0 significa que el modelo ve valor en esa apuesta;
    EV < 0 significa que la cuota ya tiene esa probabilidad descontada
    (o de mas) y no conviene apostarla aunque la probabilidad sea alta."""
    return probabilidad * cuota_decimal - 1.0


def analizar_partido(local: dict, visita: dict, promedio_liga: float, rho: float = None):
    lam_local = (local["xg_pond"] * visita["xga_pond"] / promedio_liga) * VENTAJA_LOCAL
    lam_visita = (visita["xg_pond"] * local["xga_pond"] / promedio_liga) * FACTOR_VISITA

    matriz = matriz_marcadores(lam_local, lam_visita, rho=rho)
    p_l, p_e, p_v = probabilidades_1x2(matriz)
    p_btts_si, p_btts_no = probabilidad_btts(matriz)
    top3 = top_marcadores(matriz, 3)

    return {
        "lam_local": lam_local,
        "lam_visita": lam_visita,
        "matriz": matriz,
        "p_local": p_l,
        "p_empate": p_e,
        "p_visita": p_v,
        "p_btts_si": p_btts_si,
        "p_btts_no": p_btts_no,
        "top3": top3,
    }


# ======================================================================
# 4) IMPRESION DEL REPORTE
# ======================================================================

LINEAS_OU = [1.5, 2.5, 3.5, 4.5]


def imprimir_reporte(local: dict, visita: dict, promedio_liga: float, cuotas: dict = None, rho: float = None):
    if rho is None:
        rho = RHO_DIXON_COLES
    a = analizar_partido(local, visita, promedio_liga, rho=rho)
    cuotas = cuotas or {}

    print("=" * 64)
    print(f"  {local['nombre']}  (Local)   vs   {visita['nombre']}  (Visitante)")
    print("=" * 64)

    print(f"\nPesos usados: {PESO_HISTORICO*100:.1f}% Clausura + {PESO_ACTUAL*100:.1f}% actual "
          f"(bayesiano, K={K_BAYESIANO}, {PARTIDOS_JUGADOS_ACTUAL} partidos)   |   "
          f"Dixon-Coles rho={rho}")

    def flag(e):
        return "  [!] sin historial de Clausura, se uso promedio de liga" if e["sin_historial"] else ""

    print("\nxG / xGA ponderados:")
    print(f"  {local['nombre']:<22} xG={local['xg_pond']:.2f}   xGA={local['xga_pond']:.2f}{flag(local)}")
    print(f"  {visita['nombre']:<22} xG={visita['xg_pond']:.2f}   xGA={visita['xga_pond']:.2f}{flag(visita)}")

    print("\nGoles esperados en ESTE partido (ataque propio vs defensa rival, con ventaja de local):")
    print(f"  {local['nombre']:<22} {a['lam_local']:.2f}")
    print(f"  {visita['nombre']:<22} {a['lam_visita']:.2f}")
    print(f"  Combinado (total de goles esperado del partido): {a['lam_local'] + a['lam_visita']:.2f}")

    def linea_ev(etiqueta: str, prob: float, clave_cuota: str, ancho: int = 20):
        texto = f"  {etiqueta:<{ancho}} {prob*100:5.1f}%"
        cuota = cuotas.get(clave_cuota)
        if cuota:
            ev = calcular_ev(prob, cuota)
            marca = " <-- VALOR" if ev > 0 else ""
            texto += f"    cuota {cuota:.2f}   EV {ev*100:+6.1f}%{marca}"
        return texto

    print("\n1X2:")
    print(linea_ev(f"Gana {local['nombre']}", a["p_local"], "local"))
    print(linea_ev("Empate", a["p_empate"], "empate"))
    print(linea_ev(f"Gana {visita['nombre']}", a["p_visita"], "visita"))

    print("\nAmbos anotan (BTTS):")
    print(linea_ev("Si", a["p_btts_si"], "btts_si"))
    print(linea_ev("No", a["p_btts_no"], "btts_no"))

    print("\nOver / Under:")
    for linea in LINEAS_OU:
        p_over, p_under = probabilidades_over_under(a["matriz"], linea)
        print(f"  {linea}   Over {p_over*100:5.1f}%   |   Under {p_under*100:5.1f}%")

    print("\nTop 3 marcadores mas probables:")
    for i, j, p in a["top3"]:
        print(f"  {local['nombre']} {i} - {j} {visita['nombre']:<15}  {p*100:5.1f}%")
    print()
    if not cuotas:
        print("(Tip: pasa --cuota-local, --cuota-empate, --cuota-visita, --cuota-btts-si o "
              "--cuota-btts-no para ver el EV de cada cuota que te ofrece la casa de apuestas.)\n")


# ======================================================================
# 5) CLI
# ======================================================================

def main():
    equipos, promedio_liga = construir_equipos()

    p = argparse.ArgumentParser(description="Predictor Liga MX - xG/xGA ponderado")
    p.add_argument("--local", type=str, help="Equipo local")
    p.add_argument("--visita", type=str, help="Equipo visitante")
    p.add_argument("--listar", action="store_true", help="Lista los nombres de equipo validos y termina")
    p.add_argument("--cuota-local", type=float, help="Cuota decimal que ofrece la casa para 'gana local' (calcula EV)")
    p.add_argument("--cuota-empate", type=float, help="Cuota decimal para 'empate' (calcula EV)")
    p.add_argument("--cuota-visita", type=float, help="Cuota decimal para 'gana visita' (calcula EV)")
    p.add_argument("--cuota-btts-si", type=float, help="Cuota decimal para 'ambos anotan: si' (calcula EV)")
    p.add_argument("--cuota-btts-no", type=float, help="Cuota decimal para 'ambos anotan: no' (calcula EV)")
    p.add_argument("--rho", type=float, default=RHO_DIXON_COLES,
                    help=f"Rho de Dixon-Coles a usar (default {RHO_DIXON_COLES}). Pasa 0 para desactivar el ajuste.")
    args = p.parse_args()

    if args.listar:
        print("Equipos disponibles:")
        for nombre in sorted(equipos):
            print(" -", nombre)
        return

    nombre_local = args.local
    nombre_visita = args.visita

    if not nombre_local:
        nombre_local = input("Equipo LOCAL: ").strip()
    if not nombre_visita:
        nombre_visita = input("Equipo VISITANTE: ").strip()

    local = buscar_equipo(equipos, nombre_local)
    visita = buscar_equipo(equipos, nombre_visita)

    if local is None:
        print(f"No reconozco el equipo '{nombre_local}'. Corre con --listar para ver los nombres validos.")
        sys.exit(1)
    if visita is None:
        print(f"No reconozco el equipo '{nombre_visita}'. Corre con --listar para ver los nombres validos.")
        sys.exit(1)

    cuotas = {
        "local": args.cuota_local,
        "empate": args.cuota_empate,
        "visita": args.cuota_visita,
        "btts_si": args.cuota_btts_si,
        "btts_no": args.cuota_btts_no,
    }
    cuotas = {k: v for k, v in cuotas.items() if v}

    imprimir_reporte(equipos[local], equipos[visita], promedio_liga, cuotas, rho=args.rho)


if __name__ == "__main__":
    main()
