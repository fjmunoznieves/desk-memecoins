# Criterio de entrega del 20-dic (fijado el 10-dic 00:45 UTC, ANTES de ver el resultado)

Este archivo queda en el historial de git con su fecha. No se edita después; si algo cambia, se agrega abajo con fecha y el OK de Fran.

## Qué se mide (lo que corre hoy, sin cambios)
- W congelado (3-dic), W-3 BSC (desde 9-dic 09:15 UTC), W-4 RH (desde 9-dic 10:15 UTC), W-R (desde 9-dic 14:15 UTC).
- 20 USD por señal, 6 % de costos, salida de cada regla tal como está hoy.
- Las señales "sin datos" (rugs, pools borrados) cuentan como pérdida total (−20 USD). No se excluyen.

## Respuesta: SÍ o NO, sin reinterpretar
Una regla GENERA solo si cumple las 3 a la vez:
1. ≥ 30 señales medidas (contando los rugs).
2. Acierto ≥ 33 %.
3. Neto positivo SIN sus 3 mejores tokens.

Si no cumple → NO. Se recomienda apagarla. No se propone "una variante más" de la misma regla.
Si cumple pero falla t > 3 (scripts/w_siete_pruebas.py) → "SÍ, pero aún puede ser suerte": sigue en papel, nunca plata real.

## Cómo puede verificarlo Fran sin depender de Claude
- Cada entrada y salida se publicó en vivo en el issue #526 (frente-w) con fecha de GitHub.
- La entrega trae la lista completa: ticker, contrato, hora, precio de entrada, salida, USD, enlace DexScreener.
- Las cifras salen de `python3 scripts/tabla_w.py` sobre datos/frente_w.tsv; cualquiera puede correrlo.
