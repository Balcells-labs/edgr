"""Ejecución diaria de Edgr v0.1.

1. Descarga precios y volumen del universo.
2. Calcula las fórmulas por activo.
3. Detecta señales y las ordena por prioridad.
4. Registra previsiones (rango al 80 % a 1 semana y 1 mes).
5. Evalúa las previsiones cuyo horizonte ya ha vencido.
6. Guarda data/AAAA-MM-DD.json, data/latest.json, data/previsiones.csv,
   data/evaluaciones.csv e informe.md.

Uso:  python -m edgr.run            (datos reales de Yahoo Finance)
      python -m edgr.run --demo     (datos simulados, para probar sin red)
"""
import argparse
import csv
import json
import math
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import config as C
from . import formulas as F
from . import carteras as K
from . import seleccion as S

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(RAIZ, "data")
CAMPOS_PREV = ["fecha_prevision", "ticker", "nombre", "horizonte", "sesiones",
               "precio_base", "minimo", "maximo", "confianza", "direccion",
               "version_modelo"]
CAMPOS_EVAL = CAMPOS_PREV + ["fecha_resultado", "precio_resultado", "dentro_rango",
                             "direccion_real", "acierto_direccion"]


# ---------------------------------------------------------------- datos
def descargar(tickers: list[str]) -> dict[str, pd.DataFrame]:
    import yfinance as yf
    out = {}
    for t in tickers:
        try:
            df = yf.Ticker(t).history(period="2y", interval="1d", auto_adjust=True)
            df = df[["Close", "Volume"]].dropna(subset=["Close"])
            df.index = df.index.tz_localize(None).normalize()
            if len(df):
                out[t] = df
            else:
                print(f"[aviso] {t}: sin datos")
        except Exception as e:  # un activo caído no debe tumbar el resto
            print(f"[aviso] {t}: {e}")
    return out


def datos_demo(tickers: list[str]) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(42)
    fechas = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=500)
    out = {}
    for i, t in enumerate(tickers):
        n = 20 if t == "ANT" else len(fechas)          # Anthropic: poco historial
        r = rng.normal(0.0004, 0.02, n)
        r[-1] = 0.06 if t == "NVDA" else r[-1]         # forzar una señal
        precios = 100 * np.exp(np.cumsum(r))
        vol = rng.lognormal(15, 0.3, n)
        vol[-1] = vol[-1] * (4 if t == "MRL.MC" else 1)
        out[t] = pd.DataFrame({"Close": precios, "Volume": vol}, index=fechas[-n:])
    return out


# ---------------------------------------------------------------- cálculo
def analizar(datos: dict[str, pd.DataFrame]) -> list[dict]:
    filas = []
    for a in C.UNIVERSO:
        t = a["ticker"]
        if t not in datos:
            filas.append({**a, "estado": "sin datos"})
            continue
        df = datos[t]
        p, v = df["Close"], df["Volume"]
        sd = F.volatilidad_diaria(p)
        fila = {
            **a,
            "estado": "ok",
            "fecha_dato": df.index[-1].strftime("%Y-%m-%d"),
            "sesiones_historial": int(len(p)),
            "precio": round(float(p.iloc[-1]), 4),
            "var_1d": F.variacion(p, 1),
            "var_1s": F.variacion(p, 5),
            "var_1m": F.variacion(p, 21),
            "momentum_12_1": F.momentum_12_1(p),
            "volumen_z": F.volumen_anormal(v, C.VENTANA_VOLUMEN) if v.sum() > 0 else float("nan"),
            "vol_diaria": sd,
            "vol_anual": sd * math.sqrt(252) if not math.isnan(sd) else float("nan"),
            "caida_maximo": F.caida_desde_maximo(p),
        }
        ref = a.get("ref")
        fila["rent_relativa_1m"] = (F.rentabilidad_relativa(p, datos[ref]["Close"], 21)
                                    if ref and ref in datos else float("nan"))
        fila["mov_sigmas"] = (fila["var_1d"] / sd) if sd and not math.isnan(sd) else float("nan")
        filas.append(fila)
    return filas


def senales(filas: list[dict]) -> list[dict]:
    out = []
    for f in filas:
        if f.get("estado") != "ok":
            continue
        cand = []
        ms = f["mov_sigmas"]
        if not math.isnan(ms) and abs(ms) >= C.UMBRAL_MOVIMIENTO_SIGMAS:
            cand.append(("movimiento fuerte", ms,
                         f"{'sube' if ms > 0 else 'cae'} {f['var_1d']:+.1%} en un día ({abs(ms):.1f} veces su movimiento normal)"))
        vz = f["volumen_z"]
        if not math.isnan(vz) and vz >= C.UMBRAL_VOLUMEN_Z:
            cand.append(("volumen anormal", vz / 2,
                         f"volumen {vz:.1f} desviaciones por encima de su media de 20 días"))
        if f["caida_maximo"] >= -0.005 and f["sesiones_historial"] >= 252:
            cand.append(("máximo de 52 semanas", 1.0, "marca máximo del último año"))
        if f["caida_maximo"] <= -0.20:
            cand.append(("caída fuerte desde máximo", abs(f["caida_maximo"]) * 5,
                         f"está un {f['caida_maximo']:.0%} por debajo de su máximo del último año"))
        for tipo, cambio, texto in cand:
            out.append({"ticker": f["ticker"], "nombre": f["nombre"], "tipo": tipo,
                        "detalle": texto,
                        "prioridad": round(F.prioridad(f["impacto"], cambio), 3)})
    return sorted(out, key=lambda s: -s["prioridad"])


def previsiones(filas: list[dict], hoy: str) -> list[dict]:
    out = []
    for f in filas:
        if f.get("estado") != "ok" or math.isnan(f["vol_diaria"]):
            continue
        m = f["momentum_12_1"]
        direccion = "sin dato" if math.isnan(m) else ("sube" if m > 0 else "baja")
        for h, n in C.HORIZONTES.items():
            lo, hi = F.rango_prevision(f["precio"], f["vol_diaria"], n, C.Z_CONFIANZA)
            out.append({"fecha_prevision": hoy, "ticker": f["ticker"], "nombre": f["nombre"],
                        "horizonte": h, "sesiones": n, "precio_base": f["precio"],
                        "minimo": round(lo, 4), "maximo": round(hi, 4),
                        "confianza": C.CONFIANZA, "direccion": direccion,
                        "version_modelo": C.VERSION_MODELO})
    return out


# ---------------------------------------------------------------- registro
def leer_csv(ruta: str) -> list[dict]:
    if not os.path.exists(ruta):
        return []
    with open(ruta, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def escribir_csv(ruta: str, filas: list[dict], campos: list[str]) -> None:
    with open(ruta, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=campos, extrasaction="ignore")
        w.writeheader()
        w.writerows(filas)


def evaluar(pendientes: list[dict], datos: dict[str, pd.DataFrame]):
    """Separa las previsiones vencidas (las evalúa) de las que siguen abiertas."""
    abiertas, cerradas = [], []
    for pr in pendientes:
        t = pr["ticker"]
        if t not in datos:
            abiertas.append(pr)
            continue
        p = datos[t]["Close"]
        base = pd.Timestamp(pr["fecha_prevision"])
        posteriores = p[p.index > base]
        n = int(pr["sesiones"])
        if len(posteriores) < n:
            abiertas.append(pr)
            continue
        fecha_res = posteriores.index[n - 1]
        precio_res = float(posteriores.iloc[n - 1])
        real = "sube" if precio_res > float(pr["precio_base"]) else "baja"
        cerradas.append({**pr,
                         "fecha_resultado": fecha_res.strftime("%Y-%m-%d"),
                         "precio_resultado": round(precio_res, 4),
                         "dentro_rango": int(float(pr["minimo"]) <= precio_res <= float(pr["maximo"])),
                         "direccion_real": real,
                         "acierto_direccion": "" if pr["direccion"] == "sin dato" else int(pr["direccion"] == real)})
    return abiertas, cerradas


# ---------------------------------------------------------------- informe
def pct(x):
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:+.1%}"


def informe_md(hoy: str, filas: list[dict], sen: list[dict], evals: list[dict], carteras=None, sel=None) -> str:
    L = [f"# Edgr · informe del {hoy}", "",
         f"Modelo v{C.VERSION_MODELO}. Previsiones: rango con un {C.CONFIANZA:.0%} de confianza.", ""]
    L += ["## Señales del día (por prioridad)", ""]
    if sen:
        L += ["| # | Activo | Señal | Detalle | Prioridad |", "|---|---|---|---|---|"]
        for i, s in enumerate(sen[:8], 1):
            L.append(f"| {i} | {s['nombre']} | {s['tipo']} | {s['detalle']} | {s['prioridad']:.2f} |")
    else:
        L.append("Sin señales relevantes hoy.")
    L += S.seccion_md(sel, {f['ticker']: f['nombre'] for f in filas})
    L += K.seccion_md(carteras)
    for grupo in ["Índices", "IA", "Rezagadas"]:
        L += ["", f"## {grupo}", "",
              "| Activo | Precio | 1 día | 1 semana | 1 mes | vs. índice (1 m) | Momentum 12-1 | Volatilidad | Desde máximo |",
              "|---|---|---|---|---|---|---|---|---|"]
        for f in filas:
            if f["grupo"] != grupo:
                continue
            if f.get("estado") != "ok":
                L.append(f"| {f['nombre']} | sin datos | | | | | | | |")
                continue
            L.append(f"| {f['nombre']} | {f['precio']:,.2f} | {pct(f['var_1d'])} | {pct(f['var_1s'])} | "
                     f"{pct(f['var_1m'])} | {pct(f['rent_relativa_1m'])} | {pct(f['momentum_12_1'])} | "
                     f"{f['vol_anual']:.0%} | {pct(f['caida_maximo'])} |")
    total = leer_csv(os.path.join(DATA, "evaluaciones.csv"))
    if total:
        cob = np.mean([int(e["dentro_rango"]) for e in total])
        dirs = [int(e["acierto_direccion"]) for e in total if e["acierto_direccion"] != ""]
        L += ["", "## Cómo va Edgr (previsiones ya vencidas)", "",
              f"- Evaluadas: {len(total)} (hoy: {len(evals)})",
              f"- Cobertura del rango: {cob:.0%} (objetivo: {C.CONFIANZA:.0%}, hipótesis H1)",
              f"- Acierto de dirección: {np.mean(dirs):.0%} en {len(dirs)} previsiones (hipótesis H2)" if dirs else "- Acierto de dirección: aún sin datos"]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- main
def limpiar(x):
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        return None
    return x


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    os.makedirs(DATA, exist_ok=True)
    hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    tickers = [a["ticker"] for a in C.UNIVERSO]
    datos = datos_demo(tickers) if args.demo else descargar(tickers)

    filas = analizar(datos)
    sen = senales(filas)
    nuevas = previsiones(filas, hoy)

    ruta_prev = os.path.join(DATA, "previsiones.csv")
    ruta_eval = os.path.join(DATA, "evaluaciones.csv")
    historico = leer_csv(ruta_prev)
    historico = [h for h in historico if h["fecha_prevision"] != hoy]  # reejecución del mismo día
    abiertas, cerradas = evaluar([h for h in historico if h.get("estado", "abierta") == "abierta"], datos)
    ya_cerradas = [h for h in historico if h.get("estado") == "cerrada"]
    for c in cerradas:
        c_reg = {k: c[k] for k in CAMPOS_PREV}
        c_reg["estado"] = "cerrada"
        ya_cerradas.append(c_reg)
    for a in abiertas:
        a["estado"] = "abierta"
    for n in nuevas:
        n["estado"] = "abierta"
    escribir_csv(ruta_prev, ya_cerradas + abiertas + nuevas, CAMPOS_PREV + ["estado"])
    evals = leer_csv(ruta_eval) + cerradas
    escribir_csv(ruta_eval, evals, CAMPOS_EVAL)

    carteras = K.actualizar(filas, hoy, DATA)
    sel = S.calcular(filas, hoy, DATA)

    salida = {"fecha": hoy, "version_modelo": C.VERSION_MODELO, "demo": args.demo,
              "activos": [{k: limpiar(v) for k, v in f.items()} for f in filas],
              "senales": sen, "previsiones_nuevas": nuevas,
              "evaluadas_hoy": len(cerradas),
              "carteras": carteras,
              "seleccion": sel}
    for nombre in (f"{hoy}.json", "latest.json"):
        with open(os.path.join(DATA, nombre), "w", encoding="utf-8") as fh:
            json.dump(salida, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(RAIZ, "informe.md"), "w", encoding="utf-8") as fh:
        fh.write(informe_md(hoy, filas, sen, cerradas, carteras, sel))
    ok = sum(1 for f in filas if f.get("estado") == "ok")
    print(f"Edgr {hoy}: {ok}/{len(filas)} activos, {len(sen)} señales, "
          f"{len(nuevas)} previsiones nuevas, {len(cerradas)} evaluadas.")


if __name__ == "__main__":
    main()
