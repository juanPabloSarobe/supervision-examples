# Demo 02 — Zona prohibida / proximidad persona-maquinaria

Un polígono de riesgo dibujado sobre la imagen (el radio de giro de una
retroexcavadora, una carga suspendida, una zanja). Cuando una persona entra:
alerta en pantalla + evento POSS **2c** (atrapado dentro/sobre/entre) con
snapshot; al salir, evento de egreso con el tiempo de exposición.

## Correr

```bash
# Webcam: el primer cuadro se congela y dibujás la zona con el mouse
# (click = vértice, Enter = confirmar, r = rehacer). Se guarda en zona.json.
python main.py

# Reutilizar la zona ya dibujada
python main.py --zona zona.json

# Sin cámara / headless: video de gente caminando + zona rectangular central
python main.py --source demo --zona-default --sin-ventana --grabar --max-frames 300
```

## Demo en vivo sugerida

Cinta de papel marcando la "zona de riesgo" en el piso, la webcam en un
trípode o silla, y gente del público entrando y saliendo: la alerta salta en
tiempo real y los snapshots quedan como evidencia.

## Detalles que importan

- La zona se guarda en `zona.json` en **coordenadas normalizadas 0–1**: la
  podés dibujar en el ensayo y reutilizar el día de la presentación aunque
  cambie la webcam o la resolución.
- El disparo usa el **punto de apoyo** de la persona (`BOTTOM_CENTER`): la
  persona está en la zona cuando sus pies están en la zona, no cuando su
  cabeza se superpone visualmente.
- `--confirmar-frames 5` (histéresis): evita ráfagas de ingresos/egresos
  falsos cuando alguien camina justo por el borde.
- `--nombre-zona radio_retro` para que los eventos digan qué zona es.
