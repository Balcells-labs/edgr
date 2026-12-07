"""Fórmulas de Edgr (paper, sección 5). Cada función recibe series de pandas.

Todas usan solo datos hasta la fecha de cálculo (regla «sin información futura»).
"""
import math

import numpy as np
import pandas as pd


def variacion(precios: pd.Series, n: int = 1) -> float:
    """Rentabilidad de las últimas n sesiones: P(t) / P(t-n) - 1."""
    if len(precios) <= n:
        return float("nan")
    return float(precios.iloc[-1] / precios.iloc[-1 - n] - 1)


def rentabilidad_relativa(precios: pd.Series, precios_ref: pd.Series, n: int = 21) -> float:
    """RR = r(activo) - r(índice) en las últimas n sesiones (5.3)."""
    return variacion(precios, n) - variacion(precios_ref, n)


def momentum_12_1(precios: pd.Series) -> float:
    """M = P(t-1 mes) / P(t-12 meses) - 1, con meses de 21 sesiones (5.2)."""
    if len(precios) < 253:
        return float("nan")
    return float(precios.iloc[-22] / precios.iloc[-253] - 1)


def volumen_anormal(volumen: pd.Series, ventana: int = 20) -> float:
    """z = (V - media) / desviación típica de las `ventana` sesiones anteriores (5.2)."""
    if len(volumen) <= ventana:
        return float("nan")
    hist = volumen.iloc[-1 - ventana:-1]
    sd = hist.std()
    if not sd or np.isnan(sd):
        return float("nan")
    return float((volumen.iloc[-1] - hist.mean()) / sd)


def volatilidad_diaria(precios: pd.Series, ventana: int = 63) -> float:
    """Desviación típica de los rendimientos logarítmicos diarios (último trimestre)."""
    r = np.log(precios / precios.shift(1)).dropna().iloc[-ventana:]
    if len(r) < 10:
        return float("nan")
    return float(r.std())


def volatilidad_anual(precios: pd.Series, ventana: int = 63) -> float:
    """σ(anual) = σ(diaria) × √252 (5.3)."""
    return volatilidad_diaria(precios, ventana) * math.sqrt(252)


def caida_desde_maximo(precios: pd.Series, ventana: int = 252) -> float:
    """DD = P(t) / máx(P en la ventana) - 1 (5.3)."""
    p = precios.iloc[-ventana:]
    return float(p.iloc[-1] / p.max() - 1)


def rango_prevision(precio: float, sigma_diaria: float, sesiones: int, z: float) -> tuple[float, float]:
    """Rango con confianza c suponiendo paseo aleatorio log-normal sin tendencia.

    Es la previsión de referencia de v0.1: no intenta adivinar la dirección,
    solo cuánto puede moverse. Las versiones siguientes deben batirla.
    """
    s = sigma_diaria * math.sqrt(sesiones)
    return precio * math.exp(-z * s), precio * math.exp(z * s)


def prioridad(impacto: float, cambio: float, dias: float = 1.0) -> float:
    """Prioridad = (I × |Δ|) ÷ d (5.4)."""
    return impacto * abs(cambio) / max(dias, 1.0)
