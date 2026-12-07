"""Carteras ficticias de Edgr (prueba del 7 dic 2026 al 7 ene 2027).

Dos carteras de 510 € imaginarios con las 17 inversiones del universo, compradas
una sola vez con los precios del informe del 2026-12-07 y mantenidas sin tocar:
  A · Igualitaria: 30 € en cada inversión.
  B · Por fiabilidad: peso proporcional a 1 / volatilidad anual del día de inicio.

El valor de cada posición es importe × precio_hoy / precio_inicio, en la moneda
de cada activo (no se convierte divisa: se mide solo la rentabilidad del activo).
La cartera inicial está en data/carteras_inicio.json y no se cambia.
"""
import csv
import json
import os

CAMPOS = ["fecha", "cartera", "valor", "rentabilidad", "caida_maxima"]


def _leer_historial(ruta):
    if not os.path.exists(ruta):
        return []
    with open(ruta, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def actualizar(filas, hoy, data_dir):
    ruta_inicio = os.path.join(data_dir, "carteras_inicio.json")
    if not os.path.exists(ruta_inicio):
        return None
    with open(ruta_inicio, encoding="utf-8") as fh:
        inicio = json.load(fh)
    precios = {f["ticker"]: f.get("precio") for f in filas if f.get("estado") == "ok"}
    nombres = {f["ticker"]: f["nombre"] for f in filas}

    ruta_hist = os.path.join(data_dir, "carteras_historial.csv")
    historial = [h for h in _leer_historial(ruta_hist) if h["fecha"] != hoy]

    resumen = {"inicio": inicio["fecha_inicio"], "fin": inicio["fecha_fin"], "carteras": []}
    for clave, cartera in inicio["carteras"].items():
        posiciones = []
        valor = 0.0
        for ticker, p in cartera["posiciones"].items():
            precio = precios.get(ticker)
            ratio = precio / p["precio_inicio"] if precio else None
            v = p["importe"] * ratio if ratio else p["importe"]
            valor += v
            posiciones.append({"nombre": nombres.get(ticker, ticker), "importe": p["importe"],
                               "valor": v, "rent": (ratio - 1) if ratio else None})
        capital = cartera["capital"]
        rent = valor / capital - 1
        previos = [float(h["valor"]) for h in historial if h["cartera"] == clave]
        maximo = max(previos + [capital, valor])
        caida = min([0.0] + [float(h["caida_maxima"]) for h in historial if h["cartera"] == clave]
                    + [valor / maximo - 1])
        historial.append({"fecha": hoy, "cartera": clave, "valor": round(valor, 2),
                          "rentabilidad": round(rent, 5), "caida_maxima": round(caida, 5)})
        con_dato = [p for p in posiciones if p["rent"] is not None]
        mejor = max(con_dato, key=lambda p: p["rent"]) if con_dato else None
        peor = min(con_dato, key=lambda p: p["rent"]) if con_dato else None
        resumen["carteras"].append({"clave": clave, "nombre": cartera["nombre"], "capital": capital,
                                    "valor": valor, "rent": rent, "caida_maxima": caida,
                                    "mejor": mejor, "peor": peor})

    historial.sort(key=lambda h: (h["fecha"], h["cartera"]))
    with open(ruta_hist, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(historial)
    return resumen


def seccion_md(resumen):
    if not resumen:
        return []
    L = ["", f"## Carteras ficticias (prueba del {resumen['inicio']} al {resumen['fin']})", "",
         "| Cartera | Invertido | Valor hoy | Rentabilidad | Peor caída | Mejor posición | Peor posición |",
         "|---|---|---|---|---|---|---|"]
    for c in resumen["carteras"]:
        mejor = f"{c['mejor']['nombre']} {c['mejor']['rent']:+.1%}" if c["mejor"] else "—"
        peor = f"{c['peor']['nombre']} {c['peor']['rent']:+.1%}" if c["peor"] else "—"
        L.append(f"| {c['nombre']} | {c['capital']:.0f} € | {c['valor']:.2f} € | {c['rent']:+.2%} | "
                 f"{c['caida_maxima']:.2%} | {mejor} | {peor} |")
    return L
