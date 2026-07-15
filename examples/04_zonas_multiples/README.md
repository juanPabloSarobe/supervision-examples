# Demo 04 — Zonas múltiples (geocercas)

Generalización del demo 02: en vez de una sola zona de riesgo, se pueden
dibujar **N zonas simultáneas**, cada una tipificada como **segura** o
**prohibida**. El sistema detecta por separado cuándo una persona está en
cada una.

- Zona **prohibida**: alerta en pantalla + evento POSS **2c** (atrapado
  dentro/sobre/entre), `tipo_acto=acto_inseguro`.
- Zona **segura**: se registra el ingreso/egreso (`tipo_acto=acto_seguro`),
  pero **sin** alerta visual — es informativa, no es una zona de riesgo.

## Correr

```bash
# Dibujás las zonas con el mouse (loop): click=vértice, Enter confirma,
# 'r' rehace. Por consola te pregunta nombre y tipo de cada una, y si
# querés agregar otra. Se guardan en zonas.json.
python main.py

# Reutilizar zonas ya dibujadas
python main.py --zonas zonas.json

# Sin cámara / headless: video de gente caminando + 2 zonas de ejemplo
python main.py --source demo --zonas-default --sin-ventana --grabar --max-frames 300
```

## Detalles que importan

- Las zonas se guardan en `zonas.json` en **coordenadas normalizadas 0–1**
  (misma convención que `zona.json` del demo 02): sobreviven un cambio de
  webcam o resolución.
- El disparo usa el **punto de apoyo** de la persona (`BOTTOM_CENTER`): está
  en la zona cuando sus pies están adentro, no cuando la cabeza se
  superpone visualmente.
- `--confirmar-frames 5` (histéresis): evita ráfagas de ingresos/egresos
  falsos cuando alguien camina justo por el borde.
- La categoría POSS de las zonas "prohibida" está fija en `2c` — todavía no
  es configurable por zona (queda para una iteración futura si hace falta
  distinguir, por ejemplo, "golpeado por" de "atrapado" según la zona).
