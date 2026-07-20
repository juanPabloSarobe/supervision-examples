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

## Integración con incident-free (`--incident-free`)

Si la permanencia en la zona se sostiene (default: **5 s**, configurable con
`--alerta-seg`), el demo envía la observación al dashboard de
[incident-free_systemic_learning](https://github.com/juanPabloSarobe/incident-free_systemic_learning)
por la misma API que usa el bot de WhatsApp — la cámara se vuelve un
observador más, con `canal: "camara"` para distinguirla en los KPIs:

```bash
# con el dashboard corriendo (docker compose up -d en incident-free):
python main.py --incident-free                  # webcam + envío a los 5 s
python main.py --incident-free --alerta-seg 3   # umbral más corto para ensayar
```

- La observación llega con folio (OBS-XXXX), categoría **2 (Posiciones de
  las Personas)** sub-ítem **c** (atrapado dentro/sobre/entre), tipo
  `inseguro`, prioridad según severidad y el **snapshot anotado como foto de
  evidencia** (con la zona y las cajas dibujadas). Una observación por
  persona (track) por episodio; si sale y vuelve a entrar puede generar otra.
- El reloj de los 5 s arranca cuando el ingreso se **confirma** (histéresis
  de `--confirmar-frames`), no cuando la persona pisa la zona.
- Los datos que la cámara no sabe (lugar, servicio/obra, severidad) salen de
  `camara.json` (copiar de [`camara.example.json`](camara.example.json));
  sin ese archivo se usan valores simulados de demo.
- Si el dashboard no está corriendo, se loguea el error por consola y el
  demo sigue: el evento igual queda en el registro local.
- El envío corre en un hilo aparte: el video en vivo no se congela.
