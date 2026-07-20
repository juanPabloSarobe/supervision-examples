# Supervision Examples — Showcase HSE con visión por computadora

Demos ejecutables en vivo (webcam + notebook, sin hardware especial) de
visión por computadora aplicada a HSE y operaciones en la industria
energética, construidos sobre [Supervision de Roboflow](https://supervision.roboflow.com/).
Cada demo emite eventos con la taxonomía de la tarjeta de observaciones
**POSS016-F1 (SIMA)** — el mismo lenguaje que las observaciones humanas.

Plan completo del proyecto: [PLAN.md](PLAN.md).

## Qué es Supervision (y qué no es)

Supervision **no es el modelo de visión, es la caja de herramientas alrededor
del modelo**. Los "ojos" los pone un modelo de detección (YOLO, RF-DETR, uno
entrenado a medida); Supervision aporta lo que va después: formato común de
detecciones, tracking (seguir al mismo objeto entre cuadros), zonas
poligonales, líneas de conteo, anotadores y utilidades de video.

## Demos

| Demo | Caso HSE | Categoría POSS | Herramienta clave |
|---|---|---|---|
| [01 — Conteo vehicular](examples/01_conteo_vehiculos/) | Registro de entrada/salida de vehículos con hora | 7 (neutro) | `LineZone` + tracking |
| [02 — Zona prohibida](examples/02_zona_prohibida/) | Persona cerca de maquinaria / en zona de riesgo | 2b/2c | `PolygonZone` + zona dibujada con el mouse |
| [03 — EPP: casco](examples/03_epp/) | Persona sin casco → semáforo rojo + evento | 3a | Modelo de PPE + asociación persona↔casco |
| [04 — Zonas múltiples](examples/04_zonas_multiples/) | Persona en zona segura / prohibida (geocercas simultáneas) | 2c (prohibida) | `PolygonZone` × N + tipificación segura/prohibida |

### Arranque rápido

```bash
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

cd examples/01_conteo_vehiculos
python main.py --source demo    # video de muestra; sin --source usa la webcam
```

La primera corrida descarga modelos y videos de muestra (~50 MB); requiere
internet una vez, después todo funciona **offline** — importante para
presentar sin depender del WiFi del lugar.

Convención de `--source` en todos los demos: `0` webcam integrada, `1` webcam
USB, `rtsp://...` cámara IP, ruta de archivo, o `demo` (video de muestra).
Flags comunes: `--grabar`, `--sin-ventana` (headless), `--max-frames`.

¿Sin webcam ni pantalla (servidor, CI, sesión remota de Claude Code)?
`python verificar_contrato.py` valida el contrato de eventos sin descargar
nada; la guía completa está en [docs/trabajo-remoto.md](docs/trabajo-remoto.md).

## Guion de showcase sugerido

Orden: **01 → 02 → 03** (de lo más simple a lo más impactante).

1. **Conteo vehicular** (video de muestra de tráfico): "cada cruce queda
   registrado con hora, sentido y tipo de vehículo — esto es el control de
   entrada/salida de un yacimiento con las cámaras que ya tienen".
2. **Zona prohibida** (en vivo): cinta de papel marcando la zona en el piso,
   webcam en trípode, gente del público entrando y saliendo. Se dibuja la
   zona con el mouse delante de todos. "Esto es el radio de giro de una
   retroexcavadora: la alerta salta sola y queda la evidencia".
3. **EPP** (en vivo, el momento fuerte): alguien se pone y se saca un casco
   real y el semáforo cambia en tiempo real. "Un observador que nunca se
   cansa, y cada incumplimiento queda con foto, hora y duración".

Qué preparar: casco de obra, cinta de papel, trípode (o silla), HDMI a la
pantalla grande. **Ensayar el demo 03 antes, con el casco real y la luz real
del lugar** (los modelos de PPE están entrenados en obra; el interior de un
auditorio es otro mundo — el README del demo tiene el plan B).

## Hardware

### Lo que hace falta (spoiler: poco)

La inteligencia corre en la computadora; la cámara solo entrega video. No
existe "cámara con IA" que haga falta comprar.

| Equipo | Rol | Rendimiento esperado |
|---|---|---|
| MacBook / Mac mini (Apple Silicon) | Desarrollo y showcase | PyTorch usa la GPU integrada (Metal/MPS) solo: tiempo real cómodo con YOLOv8n |
| PC con GPU NVIDIA (ej. RTX 3080 12 GB) | Piloto multicámara | 200+ FPS con YOLOv8n → **8–15 cámaras simultáneas** en una sola máquina; permite modelos más grandes y reentrenar con imágenes del cliente |
| Solo CPU (notebook común) | Pruebas | 5–15 FPS con YOLOv8n a resolución moderada: alcanza para demos |
| NVIDIA Jetson (Orin Nano, ~USD 250–500) | Edge en campo, futuro | Análisis al lado de la cámara, sin PC |

En Windows/Linux con NVIDIA: instalar PyTorch con CUDA **antes** de
`requirements.txt` (selector en [pytorch.org](https://pytorch.org/get-started/locally/)).
En Mac no hay que hacer nada especial.

macOS pide permiso de cámara para Terminal la primera vez
(Configuración → Privacidad y seguridad → Cámara): si la ventana sale negra,
es eso.

### La escalera de despliegue

1. **Casa**: MacBook + cámara integrada. Inversión: $0.
2. **Showcase**: Mac mini + webcam USB en trípode + HDMI.
3. **Piloto real**: PC con GPU conectada a la red del CCTV existente, leyendo
   las cámaras por RTSP (misma base de código, cambia `--source`).
4. **Producción en campo**: Jetson junto a las cámaras, eventos al tablero.

## Reutilizar las cámaras que ya existen: RTSP

**El argumento comercial: no hace falta comprar cámaras.** Casi todas las
cámaras IP (Hikvision y Dahua dominan el mercado) y los grabadores NVR/DVR
publican su video por **RTSP**, un protocolo estándar. Es una URL que en vez
de una página devuelve video en vivo:

```
rtsp://usuario:contraseña@192.168.1.108:554/ruta_del_stream
```

Cómo funciona: el cliente negocia la sesión por el puerto 554, el video viaja
comprimido (H.264/H.265, ~2–4 Mbps por cámara 1080p), OpenCV lo decodifica y
lo entrega cuadro a cuadro al modelo. Latencia típica: 0.5–2 s — irrelevante
para alertas de seguridad.

Datos útiles:

- **Main stream vs sub stream**: las cámaras publican dos calidades. Para
  detección conviene el **sub stream** (los modelos trabajan a ~640 px
  igual): ahorra red y no molesta a la grabación existente.
  - Hikvision: `rtsp://usuario:clave@IP:554/Streaming/Channels/102`
    (`101` = cám. 1 main, `102` = cám. 1 sub)
  - Dahua: `rtsp://usuario:clave@IP:554/cam/realmonitor?channel=1&subtype=1`
- **Cámaras analógicas viejas**: la cámara no habla red, pero el DVR que las
  digitaliza sí — se lee el canal del DVR por RTSP sin cambiar cámaras.
- **Qué pedirle al administrador del CCTV**: acceso a la red/VLAN de cámaras,
  un usuario de solo-lectura, y marca/modelo para armar la URL.
- **El ritual de verificación**: probar la URL en **VLC** (Medio → Abrir
  ubicación de red). Si VLC la muestra, los demos funcionan con esa misma URL
  (`--source "rtsp://..."`). Si VLC no puede, el problema es
  red/credenciales/URL.
- **Seguridad**: RTSP viaja sin cifrar — nunca exponerlo a internet; acceso
  remoto solo por VPN. Una sola sesión por cámara para no cargar el equipo.

## Arquitectura de eventos

```
cámara (webcam / RTSP / video)
   → modelo (YOLO / PPE)  → tracking  → regla (línea / zona / EPP)
   → comun/eventos.py
        ├── salida/eventos.jsonl      (contrato JSON, taxonomía POSS016-F1)
        ├── salida/registro.csv       (resumen tabular)
        └── salida/eventos/ev_*.jpg   (snapshot anotado = evidencia)
   → comun/incident_free.py  (demo 03 con --incident-free)
        └── POST /api/bot/persist → dashboard incident-free → tablero
```

Cada evento lleva `categoria_poss` (código de la tarjeta, o `null` si es un
evento operativo neutro como un conteo), `tipo_acto`, `tracker_id` y
timestamp. Los estados se registran como par `ingreso`/`egreso` (el egreso
lleva `duracion_seg`).

La integración con
[incident-free_systemic_learning](https://github.com/juanPabloSarobe/incident-free_systemic_learning)
ya funciona en el demo 03: una falta de casco sostenida (10 s) se envía como
observación real al dashboard — con folio, categoría 3 (EPP), prioridad roja
y el snapshot como evidencia — por la misma API que usa el bot de WhatsApp.
La cámara es, literalmente, un observador más que nunca se cansa. Detalles en
el [README del demo 03](examples/03_epp/README.md#integración-con-incident-free---incident-free).

## Roadmap

- Demo 05: velocidad vehicular con calibración de perspectiva.
- Patentes + OCR (registro de qué vehículo, no solo cuántos).
- Maquinaria trabajando vs. detenida (análisis de movimiento).
- Lectura de instrumentos analógicos.
- Despliegue edge (Jetson) y multicámara.
