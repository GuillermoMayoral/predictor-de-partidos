#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Predictor Liga MX - Regresion a la Media Ponderada (xG / xGA)
================================================================
Version autocontenida: sin scraping, sin FotMob, sin navegador. Los
datos de xG/xGA se cargaron a mano desde las capturas de la app de
FotMob (Clausura 2025/2026 completo + Apertura 2026/2027 Jornada 1).

Metodologia
-----------
    xG_ponderado  = 0.70 * xG_promedio(Clausura pasado, por partido)  + 0.30 * xG_promedio(Apertura actual, por partido)
    xGA_ponderado = 0.70 * xGA_promedio(Clausura pasado, por partido) + 0.30 * xGA_promedio(Apertura actual, por partido)

El Clausura pasado se dividio entre 17 partidos jugados. El Apertura
actual (Jornada 1) NO se divide porque ya es el promedio de 1 partido.

Con el xG/xGA ponderado de cada equipo se arma un modelo de Poisson:

    goles_esperados_local  = (xG_pond_local  * xGA_pond_visita / promedio_liga) * ventaja_local
    goles_esperados_visita = (xG_pond_visita * xGA_pond_local  / promedio_liga) * factor_visita

Y con esos dos "lambda" de Poisson se calculan:
    - Probabilidad de gol individual esperado por equipo
    - 1X2 (gana local / empate / gana visita)
    - Ambos anotan (BTTS) si / no
    - Tabla de Over/Under de 1.5 a 4.5
    - Top 3 marcadores mas probables

Actualizar los datos
---------------------
Cuando se juegue otra jornada, actualiza los diccionarios XG_APERTURA_ACTUAL
y XGA_APERTURA_ACTUAL de abajo con los xG/xGA acumulados de FotMob, y
cambia PARTIDOS_JUGADOS_ACTUAL al numero de jornadas ya jugadas (para
que se siga dividiendo bien y quede en "por partido").

Uso
---
    python liga_mx_predictor.py                 # modo interactivo, te pregunta los equipos
    python liga_mx_predictor.py --local "Cruz Azul" --visita "Toluca"
    python liga_mx_predictor.py --listar         # ver los nombres de equipo validos
"""

import argparse
import math
import sys
import unicodedata

# ======================================================================
# 1) DATOS (cargados a mano desde las capturas de FotMob)
# ======================================================================

PARTIDOS_JUGADOS_CLAUSURA = 17   # Clausura 2025/2026, torneo completo
PARTIDOS_JUGADOS_ACTUAL = 2      # Apertura 2026/2027, jornadas jugadas hasta ahora

PESO_HISTORICO = 0.7
PESO_ACTUAL = 0.3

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
    "Necaxa": 5.3, "Cruz Azul": 4.5, "Tijuana": 4.1, "Queretaro FC": 3.6, "Chivas": 3.3,
    "CF America": 3.1, "Toluca": 3.0, "Atlas": 2.9, "Monterrey": 2.9, "Santos Laguna": 2.8,
    "Pachuca": 2.6, "Leon": 2.2, "Puebla": 2.1, "Tigres": 2.0, "Atletico de San Luis": 1.8,
    "Atlante": 1.5, "FC Juarez": 1.4, "Pumas": 0.9,
}
XGA_APERTURA_ACTUAL = {
    "Tijuana": 1.5, "CF America": 1.7, "Necaxa": 1.7, "Toluca": 1.8, "Atlas": 2.1,
    "Puebla": 2.2, "Cruz Azul": 2.2, "Chivas": 2.3, "Pumas": 2.3, "Tigres": 2.5,
    "Pachuca": 3.0, "Santos Laguna": 3.0, "Queretaro FC": 3.1, "FC Juarez": 3.4,
    "Atlante": 3.8, "Leon": 3.8, "Atletico de San Luis": 4.5, "Monterrey": 5.0,
}

# Ajustes de localia (tipico en modelos de goles esperados: el local
# rinde ~10% mas de lo esperado, el visitante ~8% menos).
VENTAJA_LOCAL = 1.10
FACTOR_VISITA = 0.92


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


def matriz_marcadores(lambda_local: float, lambda_visita: float, max_goles: int = 9):
    return [
        [poisson_pmf(i, lambda_local) * poisson_pmf(j, lambda_visita) for j in range(max_goles + 1)]
        for i in range(max_goles + 1)
    ]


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


def analizar_partido(local: dict, visita: dict, promedio_liga: float):
    lam_local = (local["xg_pond"] * visita["xga_pond"] / promedio_liga) * VENTAJA_LOCAL
    lam_visita = (visita["xg_pond"] * local["xga_pond"] / promedio_liga) * FACTOR_VISITA

    matriz = matriz_marcadores(lam_local, lam_visita)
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


def imprimir_reporte(local: dict, visita: dict, promedio_liga: float):
    a = analizar_partido(local, visita, promedio_liga)

    print("=" * 64)
    print(f"  {local['nombre']}  (Local)   vs   {visita['nombre']}  (Visitante)")
    print("=" * 64)

    def flag(e):
        return "  [!] sin historial de Clausura, se uso promedio de liga" if e["sin_historial"] else ""

    print("\nxG / xGA ponderados (70% Clausura + 30% Apertura actual):")
    print(f"  {local['nombre']:<22} xG={local['xg_pond']:.2f}   xGA={local['xga_pond']:.2f}{flag(local)}")
    print(f"  {visita['nombre']:<22} xG={visita['xg_pond']:.2f}   xGA={visita['xga_pond']:.2f}{flag(visita)}")

    print("\nGoles esperados en ESTE partido (ataque propio vs defensa rival, con ventaja de local):")
    print(f"  {local['nombre']:<22} {a['lam_local']:.2f}")
    print(f"  {visita['nombre']:<22} {a['lam_visita']:.2f}")
    print(f"  Combinado (total de goles esperado del partido): {a['lam_local'] + a['lam_visita']:.2f}")

    print("\n1X2:")
    print(f"  Gana {local['nombre']:<20} {a['p_local']*100:5.1f}%")
    print(f"  Empate               {a['p_empate']*100:5.1f}%")
    print(f"  Gana {visita['nombre']:<20} {a['p_visita']*100:5.1f}%")

    print("\nAmbos anotan (BTTS):")
    print(f"  Si                    {a['p_btts_si']*100:5.1f}%")
    print(f"  No                    {a['p_btts_no']*100:5.1f}%")

    print("\nOver / Under:")
    for linea in LINEAS_OU:
        p_over, p_under = probabilidades_over_under(a["matriz"], linea)
        print(f"  {linea}   Over {p_over*100:5.1f}%   |   Under {p_under*100:5.1f}%")

    print("\nTop 3 marcadores mas probables:")
    for i, j, p in a["top3"]:
        print(f"  {local['nombre']} {i} - {j} {visita['nombre']:<15}  {p*100:5.1f}%")
    print()


# ======================================================================
# 5) CLI
# ======================================================================

def main():
    equipos, promedio_liga = construir_equipos()

    p = argparse.ArgumentParser(description="Predictor Liga MX - xG/xGA ponderado")
    p.add_argument("--local", type=str, help="Equipo local")
    p.add_argument("--visita", type=str, help="Equipo visitante")
    p.add_argument("--listar", action="store_true", help="Lista los nombres de equipo validos y termina")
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

    imprimir_reporte(equipos[local], equipos[visita], promedio_liga)


if __name__ == "__main__":
    main()