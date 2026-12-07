"""Regla de selección registrada el 2026-12-07 (registro/2026-12-07-prevision-seleccion.md).

Cada día calcula una clasificación provisional; el 2027-01-07 (o la primera
ejecución posterior) la marca como definitiva y comprueba la previsión.

Filtros (si falla uno, no entra):
  1. Tendencia: momentum 12-1 > 0, o > -15 % y mejor que su índice en el último mes.
  2. Volatilidad anual <= 60 %.
  3. Sin alerta grave en fundamentales: revisión manual, se anota en ALERTA_GRAVE.
  4. Fiabilidad de Edgr: >= 70 % de sus previsiones vencidas desde el inicio dentro
     del rango. Sin previsiones vencidas, el filtro queda pendiente (no excluye).
Puntuación entre las que pasan (min-max dentro del grupo): momentum 40 %,
volatilidad 25 % (menor mejor), descuento desde máximo 20 % (mayor mejor),
fiabilidad 15 %. Los pesos se reescalan si un criterio no tiene datos.
Entran las 3 mejores, más la 4.ª si está a 5 puntos o menos de la 3.ª
(menos si pasan menos de 3 los filtros).
"""
import csv
import json
import math
import os

INICIO = "2026-12-07"
FECHA_SELECCION = "2027-01-07"
PREVISION = ["ASML.AS", "TSM", "MRL.MC"]
EXCLUIDAS = ["ANT"]                      # ya en cartera, con su propio tope
ALERTA_GRAVE = {}                         # ticker -> motivo (revisión manual)
PESOS = {"momentum": 0.40, "volatilidad": 0.25, "descuento": 0.20, "fiabilidad": 0.15}
UMBRAL_FIABILIDAD = 0.70


def _ok(x):
    return x is not None and not (isinstance(x, float) and math.isnan(x))


def _cobertura(data_dir):
    ruta = os.path.join(data_dir, "evaluaciones.csv")
    cob = {}
    if not os.path.exists(ruta):
        return cob
    with open(ruta, newline="", encoding="utf-8") as fh:
        for e in csv.DictReader(fh):
            if e["fecha_prevision"] >= INICIO:
                cob.setdefault(e["ticker"], []).append(int(e["dentro_rango"]))
    return {t: (sum(v) / len(v), len(v)) for t, v in cob.items()}


def _norm(valores, inverso=False):
    v = [x for x in valores if _ok(x)]
    if not v:
        return [None] * len(valores)
    lo, hi = min(v), max(v)
    out = []
    for x in valores:
        if not _ok(x):
            out.append(None)
        elif hi == lo:
            out.append(1.0)
        else:
            out.append(((hi - x) if inverso else (x - lo)) / (hi - lo))
    return out


def calcular(filas, hoy, data_dir):
    cob = _cobertura(data_dir)
    candidatas = []
    for f in filas:
        if f.get("grupo") not in ("IA", "Rezagadas") or f["ticker"] in EXCLUIDAS:
            continue
        c = {"ticker": f["ticker"], "nombre": f["nombre"], "motivo": ""}
        if f.get("estado") != "ok":
            c["motivo"] = "sin datos"
            candidatas.append(c)
            continue
        m, rel, vol, dd = f["momentum_12_1"], f["rent_relativa_1m"], f["vol_anual"], f["caida_maximo"]
        fia, n_fia = cob.get(f["ticker"], (None, 0))
        c.update({"momentum": m, "rel_1m": rel, "volatilidad": vol, "descuento": -dd if _ok(dd) else None,
                  "fiabilidad": fia, "n_fiabilidad": n_fia})
        if not _ok(m) or not (m > 0 or (m > -0.15 and _ok(rel) and rel > 0)):
            c["motivo"] = "tendencia"
        elif not _ok(vol) or vol > 0.60:
            c["motivo"] = "volatilidad"
        elif f["ticker"] in ALERTA_GRAVE:
            c["motivo"] = "alerta grave: " + ALERTA_GRAVE[f["ticker"]]
        elif fia is not None and fia < UMBRAL_FIABILIDAD:
            c["motivo"] = f"fiabilidad {fia:.0%}"
        candidatas.append(c)

    pasan = [c for c in candidatas if not c["motivo"]]
    normas = {
        "momentum": _norm([c["momentum"] for c in pasan]),
        "volatilidad": _norm([c["volatilidad"] for c in pasan], inverso=True),
        "descuento": _norm([c["descuento"] for c in pasan]),
        "fiabilidad": _norm([c["fiabilidad"] for c in pasan]),
    }
    activos = [k for k in PESOS if any(x is not None for x in normas[k])]
    peso_total = sum(PESOS[k] for k in activos)
    for i, c in enumerate(pasan):
        c["puntos"] = round(100 * sum(PESOS[k] * (normas[k][i] or 0.0) for k in activos) / peso_total, 1) \
            if peso_total else 0.0
    pasan.sort(key=lambda c: -c["puntos"])
    elegidas = pasan[:3]
    if len(pasan) >= 4 and pasan[2]["puntos"] - pasan[3]["puntos"] <= 5:
        elegidas = pasan[:4]
    tick_eleg = [c["ticker"] for c in elegidas]
    aciertos = [t for t in PREVISION if t in tick_eleg]

    res = {"fecha": hoy, "definitiva": hoy >= FECHA_SELECCION, "criterios_con_datos": activos,
           "prevision": PREVISION, "elegidas": tick_eleg, "aciertos_prevision": len(aciertos),
           "clasificacion": pasan, "descartadas": [c for c in candidatas if c["motivo"]]}
    ruta = os.path.join(data_dir, "seleccion.json")
    previa = None
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as fh:
            previa = json.load(fh)
    if previa and previa.get("definitiva") and previa["fecha"] < hoy:
        return previa                      # la selección definitiva no se recalcula
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    return res


def seccion_md(res, nombres):
    if not res:
        return []
    estado = "DEFINITIVA" if res["definitiva"] else f"provisional (la definitiva sale el {FECHA_SELECCION})"
    prev = ", ".join(nombres.get(t, t) for t in res["prevision"])
    L = ["", f"## Selección para invertir · {estado}", "",
         f"Previsión registrada el {INICIO}: {prev}. Coinciden hoy: {res['aciertos_prevision']} de {len(res['prevision'])}.", "",
         "| # | Empresa | Puntos | Momentum 12-1 | Volatilidad | Desde máximo | Fiabilidad Edgr | Entra |",
         "|---|---|---|---|---|---|---|---|"]
    for i, c in enumerate(res["clasificacion"], 1):
        fia = f"{c['fiabilidad']:.0%} ({c['n_fiabilidad']})" if c.get("fiabilidad") is not None else "pendiente"
        L.append(f"| {i} | {c['nombre']} | {c['puntos']:.0f} | {c['momentum']:+.1%} | {c['volatilidad']:.0%} | "
                 f"{-c['descuento']:+.1%} | {fia} | {'✅' if c['ticker'] in res['elegidas'] else ''} |")
    fuera = "; ".join(f"{c['nombre']} ({c['motivo']})" for c in res["descartadas"])
    L += ["", f"No pasan los filtros: {fuera or 'ninguna'}."]
    return L
