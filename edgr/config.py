"""Universo de Edgr v0.1 (ver paper, sección 4.2).

Cada activo: ticker de Yahoo Finance, nombre, grupo, subgrupo, índice de
referencia para la rentabilidad relativa e impacto en cartera (I).
I = 1.0 si es una posición del usuario, 0.5 si solo se vigila.
"""

INDICES = [
    {"ticker": "VWCE.DE", "nombre": "FTSE All-World (VWCE)", "grupo": "Índices", "subgrupo": "Mundo", "ref": None, "impacto": 1.0},
    {"ticker": "^GSPC", "nombre": "S&P 500", "grupo": "Índices", "subgrupo": "EE. UU.", "ref": None, "impacto": 0.5},
    {"ticker": "^NDX", "nombre": "Nasdaq-100", "grupo": "Índices", "subgrupo": "Tecnología", "ref": None, "impacto": 0.5},
    {"ticker": "^SOX", "nombre": "Semiconductores (SOX)", "grupo": "Índices", "subgrupo": "Chips", "ref": None, "impacto": 0.5},
]

EMPRESAS = [
    # Grupo 1 · IA
    {"ticker": "ANT", "nombre": "Anthropic", "grupo": "IA", "subgrupo": "Modelos y nube", "ref": "^NDX", "impacto": 1.0},
    {"ticker": "AMZN", "nombre": "Amazon", "grupo": "IA", "subgrupo": "Modelos y nube", "ref": "^NDX", "impacto": 0.5},
    {"ticker": "GOOGL", "nombre": "Alphabet (A)", "grupo": "IA", "subgrupo": "Modelos y nube", "ref": "^NDX", "impacto": 0.5},
    {"ticker": "NVDA", "nombre": "NVIDIA", "grupo": "IA", "subgrupo": "Chips", "ref": "^SOX", "impacto": 0.5},
    {"ticker": "TSM", "nombre": "TSMC (ADR)", "grupo": "IA", "subgrupo": "Chips", "ref": "^SOX", "impacto": 0.5},
    {"ticker": "ASML.AS", "nombre": "ASML", "grupo": "IA", "subgrupo": "Chips", "ref": "^SOX", "impacto": 0.5},
    {"ticker": "CRWD", "nombre": "CrowdStrike", "grupo": "IA", "subgrupo": "Ciberseguridad", "ref": "^NDX", "impacto": 0.5},
    {"ticker": "PANW", "nombre": "Palo Alto Networks", "grupo": "IA", "subgrupo": "Ciberseguridad", "ref": "^NDX", "impacto": 0.5},
    {"ticker": "NET", "nombre": "Cloudflare (A)", "grupo": "IA", "subgrupo": "Ciberseguridad", "ref": "^NDX", "impacto": 0.5},
    # Grupo 2 · Oportunidades rezagadas
    {"ticker": "MC.PA", "nombre": "LVMH", "grupo": "Rezagadas", "subgrupo": "Consumo cíclico", "ref": "VWCE.DE", "impacto": 0.5},
    {"ticker": "LULU", "nombre": "Lululemon", "grupo": "Rezagadas", "subgrupo": "Consumo cíclico", "ref": "^GSPC", "impacto": 0.5},
    {"ticker": "MRL.MC", "nombre": "Merlin Properties", "grupo": "Rezagadas", "subgrupo": "Inmobiliario", "ref": "VWCE.DE", "impacto": 0.5},
    {"ticker": "KRC", "nombre": "Kilroy Realty", "grupo": "Rezagadas", "subgrupo": "Inmobiliario", "ref": "^GSPC", "impacto": 0.5},
]

UNIVERSO = INDICES + EMPRESAS

# Previsiones (protocolo, sección 9)
HORIZONTES = {"1s": 5, "1m": 21}   # en sesiones bursátiles
CONFIANZA = 0.80                   # rango con un 80 % de confianza
Z_CONFIANZA = 1.2816               # cuantil normal para el 80 %

# Umbrales de señales (v0.1, provisionales hasta fijarlos en el paper)
UMBRAL_MOVIMIENTO_SIGMAS = 2.0     # movimiento diario > 2 desviaciones típicas
UMBRAL_VOLUMEN_Z = 2.0             # volumen anormal z > 2
VENTANA_VOLUMEN = 20               # días para la media del volumen
VERSION_MODELO = "0.1"
