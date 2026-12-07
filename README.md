# Edgr — Investment Radar Bot

Agente de información y recomendación para inversión particular a largo plazo.
Este repositorio contiene el motor de datos (v0.1) descrito en el documento de
trabajo «Edgr — Investment Radar Bot».

## Qué hace cada mañana (GitHub Actions, de martes a sábado, 06:00 UTC)

1. Descarga precios y volumen de 17 activos (4 índices y 13 empresas) de Yahoo Finance.
2. Calcula las fórmulas del paper (sección 5): variación, rentabilidad relativa,
   momentum 12-1, volumen anormal, volatilidad y caída desde el máximo.
3. Detecta señales y las ordena con la fórmula de prioridad.
4. Registra previsiones: rango de precio a 1 semana y a 1 mes con un 80 % de confianza.
5. Evalúa las previsiones cuyo horizonte ya ha vencido (hipótesis H1 y H2).

## Archivos

| Archivo | Contenido |
|---|---|
| `data/AAAA-MM-DD.json` | Foto completa del día (y `data/latest.json`, la más reciente) |
| `data/previsiones.csv` | Todas las previsiones, abiertas y cerradas |
| `data/evaluaciones.csv` | Previsiones vencidas con su resultado real |
| `informe.md` | Resumen legible del último día |

El historial de commits de Git fecha cada previsión antes de conocerse el
resultado (protocolo, sección 9). Las previsiones no se editan a mano.

## Probar sin red

```
pip install -r requirements.txt
python -m edgr.run --demo
```

Edgr informa y recomienda; nunca ejecuta operaciones.
