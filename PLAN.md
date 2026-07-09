# Plan: Supervision Examples — Showcase HSE para demos en vivo

## Contexto y objetivo del proyecto

Este repositorio explora la librería [Supervision de Roboflow](https://supervision.roboflow.com/) aplicada a casos reales de HSE y operaciones en la industria energética. El objetivo inmediato es un **showcase ejecutable en vivo** (notebook + webcam, sin hardware especial) para presentar en el polo tecnológico: demostrar know-how en visión por computadora aplicada, con ejemplos que resuelven puntos de dolor reales de las operadoras, como base para luego diseñar soluciones a medida.

Supervision **no es el modelo de visión, es la caja de herramientas alrededor del modelo**: el modelo de detección lo aporta YOLO, RF-DETR, Roboflow Inference u otro. Supervision aporta el formato común de detecciones (`sv.Detections`), tracking (ByteTrack), zonas poligonales (`PolygonZone`), líneas de conteo (`LineZone`), anotadores y utilidades de video.

### Alcance acordado

El proyecto se acota a los casos de **alta viabilidad** identificados sobre la tarjeta de observaciones POSS016-F1 (SIMA):

1. **Demo 01 — Conteo y registro vehicular** (categoría 7 de la tarjeta).
2. **Demo 02 — Zona prohibida / proximidad persona-maquinaria** (categorías 2b/2c: golpeado por / atrapado entre).
3. **Demo 03 — Detección de EPP** (categoría 3: casco, chaleco).
4. **Demo 04 — Velocidad vehicular en locación** (categoría 7a) — *stretch goal*.

Los demos comparten un **módulo común de eventos** que emite JSON con la taxonomía POSS016-F1. Este proyecto es independiente del sistema [incident-free_systemic_learning](https://github.com/juanPabloSarobe/incident-free_systemic_learning) (bot de WhatsApp + SQLite + tablero), pero la costura ya queda diseñada: el día que se integren, los eventos de cámara se insertan en el mismo esquema con `source: "camera"`, como un observador más que nunca se cansa.

Fuera de alcance por ahora: patentes+OCR, reconocimiento facial (solo difuminado si hiciera falta), lectura de instrumentos.

## Casos de uso y viabilidad (relevamiento)

| Caso | ¿Se puede? | Cómo |
|---|---|---|
| Persona en zona prohibida / cerca de maquinaria | ✅ Sí (Demo 02) | Detección de personas + `PolygonZone` de riesgo → alerta + evento |
| EPP puesto o no (casco, chaleco) | ✅ Sí (Demo 03) | Modelo de PPE preentrenado (Roboflow Universe) + regla de asociación persona↔EPP |
| Conteo de vehículos | ✅ Sí (Demo 01) | `LineZone` + tracker |
| Registro de entrada/salida con hora | ✅ Sí (Demo 01) | Evento de cruce + tracker ID + log con timestamp |
| Velocidad vehicular | ⚠️ Aproximado (Demo 04) | Tracking + calibración de distancia (`ViewTransformer` / homografía) |
| Maquinaria trabajando vs. detenida | ⚠️ Aproximado | Se infiere con tracking (cambios de posición entre cuadros) — roadmap |
| Lectura de patentes | ⚠️ Combinado | Detector de patentes + OCR externo — roadmap |
| Reconocimiento facial (identidad) | ❌ Fuera de alcance | Implicancias legales/privacidad; Supervision sí puede difuminar caras |
| Patrones de riesgo | ✅ Como composición | Reglas sobre los datos de zonas, líneas y tracking |

## Estructura a crear

```
supervision-examples/
├── README.md                        # Guía principal en español (reescribir el actual)
├── PLAN.md                          # Este documento
├── requirements.txt                 # supervision[assets], ultralytics, opencv-python
├── .gitignore                       # modelos .pt, videos descargados, salidas, venv
├── comun/
│   ├── __init__.py
│   ├── eventos.py                   # Logger de eventos con taxonomía POSS016-F1
│   ├── fuentes.py                   # Apertura unificada de --source (webcam/RTSP/video/demo)
│   └── taxonomia_poss.py            # Taxonomía completa de la tarjeta SIMA
└── examples/
    ├── 01_conteo_vehiculos/
    │   ├── README.md
    │   └── main.py
    ├── 02_zona_prohibida/
    │   ├── README.md
    │   └── main.py
    ├── 03_epp/
    │   ├── README.md
    │   └── main.py
    └── 04_velocidad/                # stretch goal
        ├── README.md
        └── main.py
```

## Módulo común

### comun/taxonomia_poss.py

Taxonomía **completa** de la tarjeta de observaciones POSS016-F1 (Rev.02, 2014 — SIMA), transcripta de la tarjeta física:

```python
TAXONOMIA_POSS = {
    # 1 - Reacciones de las Personas
    "1a": "Reacciones de las Personas — Dejan el Sitio",
    "1b": "Reacciones de las Personas — Interrumpen sus Tareas",
    "1c": "Reacciones de las Personas — Reorganizan el Trabajo/Cambian de Posición",
    "1d": "Reacciones de las Personas — Aplican Precauciones",
    "1e": "Reacciones de las Personas — Cambian de Herramientas",
    # 2 - Posiciones de las Personas
    "2a": "Posiciones de las Personas — Absorber-Inhalar Sustancias Químicas",
    "2b": "Posiciones de las Personas — Golpea contra/Golpeado por",
    "2c": "Posiciones de las Personas — Atrapado dentro, sobre o entre",
    "2d": "Posiciones de las Personas — Caídas",
    "2e": "Posiciones de las Personas — Sobre esfuerzo",
    # 3 - Equipos de Protección Personal
    "3a": "EPP — Cabeza",
    "3b": "EPP — Oídos y Ojos",
    "3c": "EPP — Cara y Aparato Respiratorio",
    "3d": "EPP — Manos y Brazos",
    "3e": "EPP — Pies y Piernas",
    "3f": "EPP — Protección contra Caídas",
    "3g": "EPP — Protección contra Incendios",
    "3h": "EPP — Indumentaria de Trabajo",
    # 4 - Herramientas y Equipos
    "4a": "Herramientas y Equipos — Inadecuados",
    "4b": "Herramientas y Equipos — Defectuosos o Inseguros",
    "4c": "Herramientas y Equipos — Usados Incorrectamente",
    # 5 - Procedimientos
    "5a": "Procedimientos — No Existen",
    "5b": "Procedimientos — No se Respetan",
    "5c": "Procedimientos — No se Comprenden",
    "5d": "Procedimientos — No son Adecuados para el Trabajo",
    # 6 - Orden y Aseo
    "6a": "Orden y Aseo — Estándares Inadecuados",
    "6b": "Orden y Aseo — Bancos de Trabajo y Cajas de Herramientas",
    "6c": "Orden y Aseo — Corredores, Pasillos, Oficinas y Comedores",
    "6d": "Orden y Aseo — Almacenamiento de Materiales",
    # 7 - Vehicular
    "7a": "Vehicular — Acto Inseguro",
    "7b": "Vehicular — Condición Insegura",
    # 8 - Ambiente
    "8a": "Ambiente — Clasificación de Residuos",
    "8b": "Ambiente — Fugas - Derrames - Emisiones",
    "8c": "Ambiente — Uso de Recurso Natural",
    "8d": "Ambiente — Condición Climática Insegura",
    # 9 - Productos Químicos
    "9a": "Productos Químicos — Identificación de Productos Químicos",
    "9b": "Productos Químicos — Hojas de Seguridad",
    # 10 - Instalaciones
    "10a": "Instalaciones — Inexistentes-Defectuosas-Inseguras",
    # 11 - Otros
    "11": "Otros",
}
```

La tarjeta además clasifica cada observación como **Acto Inseguro / Acto Seguro / No Audita**; el contrato de eventos lo refleja en el campo `tipo_acto` (ver abajo). El dorso (Observación/Reconocimiento y Acciones Correctivas Realizadas) queda para la integración futura con incident-free, no para los demos.

### comun/eventos.py

Clase `RegistroEventos` que todos los demos usan para loggear. Cada evento es un dict/JSON:

```json
{
  "timestamp": "2026-07-09T14:32:07",
  "demo": "02_zona_prohibida",
  "tipo": "ingreso",
  "categoria_poss": "2c",
  "tipo_acto": "acto_inseguro",
  "descripcion": "Persona (track 17) ingresó a zona de riesgo 'radio retroexcavadora'",
  "tracker_id": 17,
  "zona": "radio_retro",
  "source": "camera",
  "frame": 1520,
  "snapshot": "salida/eventos/ev_000023.jpg"
}
```

Comportamiento:
- Escribe **JSONL** (`salida/eventos.jsonl`) + **CSV** resumido (`salida/registro.csv`).
- Guarda un **snapshot anotado** del cuadro del evento (evidencia visual — clave para la demo y para el futuro tablero).
- **`categoria_poss` es nullable**: los eventos operativos neutros (un cruce de vehículo en el Demo 01) llevan `categoria_poss: null` y `tipo_acto: null`; las categorías de la tarjeta se reservan para observaciones reales (zona prohibida, sin EPP, exceso de velocidad). Regla de validación: `categoria_poss` es `null` o una clave válida de `TAXONOMIA_POSS`.
- **Ingreso/egreso como par de eventos** (JSONL es append-only, no se edita una línea ya escrita): `tipo: "ingreso"` se emite inmediato y dispara la alerta en vivo; `tipo: "egreso"` se emite al salir e incluye `duracion_seg`. El futuro consumidor (SQLite de incident-free) los correlaciona por `tracker_id` + `zona`. Eventos puntuales (cruce de línea, exceso de velocidad) usan `tipo: "puntual"`.
- Anti-repetición: un ingreso por track por zona por ventana de tiempo configurable (no 30 eventos por segundo mientras la persona sigue adentro).
- Campo `source: "camera"` fijo: es el contrato de integración futura con el SQLite del sistema incident-free.

### comun/fuentes.py

Función única `abrir_fuente(source)` con la convención del Demo 01: `0` webcam, `rtsp://...` cámara IP, ruta de archivo, o `demo` (video de muestra de `supervision[assets]`). Todos los demos la reutilizan, junto con los flags comunes `--grabar`, `--sin-ventana`, `--max-frames`.

## Demos

### Demo 01 — Conteo y registro vehicular (categoría 7)

- Modelo: YOLOv8n filtrando clases COCO de vehículos (configurable con `--clases`, por ejemplo para contar personas).
- Tracking: ByteTrack (en 0.28 `sv.ByteTrack` está deprecado a favor del paquete `trackers`; usar `trackers.ByteTrackTracker` si está disponible, con fallback).
- `sv.LineZone` configurable (default horizontal al medio del cuadro); anotadores (cajas, etiquetas con tracker_id, trazas, contador de línea); ventana en vivo con FPS y tecla `q`; grabación opcional; resumen por consola al salir (totales por dirección y por clase).
- Log vía `comun/eventos.py`: cada cruce = evento `tipo: "puntual"` con `categoria_poss: null` (evento operativo, no observación de seguridad), timestamp real en vivo / tiempo de video en archivos, tracker_id, clase y dirección. El CSV por cruce se conserva.
- Usa `comun/fuentes.py`.

**Demo en vivo en el polo:** video de muestra, o webcam apuntando a la calle/estacionamiento.

### Demo 02 — Zona prohibida / proximidad (categorías 2b/2c)

- Modelo: YOLOv8n detectando `person` (COCO). Opcional: sumar clases de maquinaria vía modelo de construcción de Roboflow Universe o YOLO-World, pero **la zona puede ser estática** (dibujada sobre el área donde está la máquina) — más simple y robusto para el showcase.
- **Definición interactiva de la zona**: al arrancar en modo webcam/video, el primer cuadro se congela y el usuario dibuja el polígono con clicks del mouse (Enter para confirmar, `r` para rehacer). La zona se guarda en `zona.json` **en coordenadas normalizadas 0–1** (más la resolución de origen como referencia), y se reescala al cargar con `--zona zona.json` — así el archivo sobrevive un cambio de webcam o de resolución entre el ensayo y la presentación. Fallback `--zona-default` (polígono central) para modo headless.
- Pipeline: detección de personas → ByteTrack → `sv.PolygonZone` + `PolygonZoneAnnotator` → regla de eventos:
  - Ingreso de un track a la zona → evento `tipo: "ingreso"`, `categoria_poss: "2c"`, snapshot, borde de zona en rojo + banner "ALERTA" en pantalla.
  - Egreso → evento `tipo: "egreso"` con `duracion_seg`.
  - Contador en pantalla de personas dentro de la zona.
- Salidas: ventana anotada, `eventos.jsonl` + snapshots, grabación opcional.

**Demo en vivo en el polo:** cinta de papel marcando una "zona de riesgo" en el piso, la webcam en un trípode/silla, y gente del público entrando y saliendo. La alerta salta en pantalla en tiempo real.

### Demo 03 — Detección de EPP (categoría 3)

- Modelo: modelo de PPE preentrenado de Roboflow Universe (clases típicas: `helmet`/`hardhat`, `no-helmet`, `vest`, `person`). Elegir uno con licencia permisiva y pesos descargables; documentar en el README del demo cuál se usó y alternativas (incluida la vía Roboflow Inference con API key para quien la tenga). Fallback didáctico: YOLO-World con vocabulario `["person", "helmet", "safety vest"]` si el modelo específico no está disponible.
- Regla de detección de incumplimiento, en orden de preferencia:
  1. **Clase explícita del modelo** (`no-helmet`/`no_hardhat`): más robusta; si el modelo la trae, se usa directamente.
  2. **Heurística geométrica como fallback** (necesaria con YOLO-World, que no tiene clase negativa): para cada `person`, casco cuyo centro caiga en el tercio superior de la caja de la persona (chaleco en el tercio medio).
- Histéresis: persona sin casco durante N cuadros consecutivos (configurable, default ~15) → evento `tipo: "ingreso"` (estado de incumplimiento), `categoria_poss: "3a"` (`"3h"` para chaleco), snapshot, caja en rojo con etiqueta "SIN CASCO"; al recuperar el EPP → `tipo: "egreso"` con `duracion_seg`.
- Semáforo en pantalla: verde (todos con EPP) / rojo (al menos una persona sin EPP) — lenguaje visual que ya usa el tablero del sistema incident-free.
- Salidas: ventana anotada, `eventos.jsonl` + snapshots, grabación opcional.

**Demo en vivo en el polo:** el momento "wow" — una persona frente a la cámara se pone y se saca un casco real y el semáforo cambia en vivo. Conseguir un casco de obra para la presentación. **Riesgo conocido**: los modelos de PPE están entrenados con imágenes de obra (exterior, distancia media); una persona en primer plano en interior puede degradar la detección. El guion incluye un **ensayo previo obligatorio** con el casco real y la iluminación real del lugar, y un video de obra como plan B si el modelo no acompaña.

### Demo 04 — Velocidad vehicular en locación (categoría 7a) — stretch goal

- Basado en el ejemplo de estimación de velocidad de Supervision: tracking + transformación de perspectiva (`sv.ViewTransformer`) con 4 puntos de referencia de distancia conocida, velocidad = desplazamiento real / tiempo entre cuadros.
- Calibración: los 4 puntos se definen con clicks (mismo patrón interactivo del Demo 02, también guardados normalizados) + `--distancia-metros`.
- Umbral `--limite-kmh` (default 20, típico de locación): excederlo → evento `tipo: "puntual"`, `categoria_poss: "7a"` con la velocidad estimada, snapshot, etiqueta de velocidad en rojo.
- Solo con video de muestra o RTSP real; no tiene demo en vivo con webcam en interior. Documentar margen de error (es estimación, no cinemómetro homologado).

## README.md principal (español)

- Qué es Supervision y qué NO es.
- Tabla de casos de uso → viabilidad → demo correspondiente (la de arriba).
- **Guion de presentación showcase**: orden sugerido para el polo (01 → 02 → 03), qué preparar (casco, cinta, trípode, ensayo previo del Demo 03), y qué contar de cada demo (el punto de dolor real que ataca, con referencia a la categoría de la tarjeta de observaciones).
- Sección hardware: webcam USB / cámara IP RTSP / video grabado; requisitos de cómputo (CPU vs GPU vs Jetson Orin Nano como camino a edge en campo); cómo apuntar el mismo código a `rtsp://...`.
- Arquitectura de eventos: el JSON común, la taxonomía POSS016-F1, y la integración futura con el sistema incident-free (diagrama simple: cámara → eventos.jsonl → [futuro] SQLite → tablero).
- Roadmap: patentes+OCR, maquinaria trabajando/detenida, lectura de instrumentos analógicos, edge deployment.

## requirements.txt

`supervision[assets]>=0.28.0`, `ultralytics`, `opencv-python` (`trackers` opcional). El Demo 03 puede sumar dependencia según el modelo elegido (documentarla en su README, no en el global, para que 01 y 02 sigan siendo livianos).

## Orden de implementación

1. `comun/` (fuentes + eventos + taxonomía) — es la base de todo.
2. Demo 01 (spec de arriba sobre el módulo común).
3. Demo 02 (reutiliza el 90% del pipeline del 01, cambia LineZone por PolygonZone).
4. Demo 03 (suma el modelo de PPE y la regla de asociación).
5. README principal con el guion de showcase.
6. Demo 04 si queda tiempo.

Cada demo se commitea funcionando de forma independiente: en cualquier punto del desarrollo hay algo mostrable.

## Verificación

Sin webcam ni display en el entorno de desarrollo remoto, cada demo se verifica en modo headless:

1. `pip install -r requirements.txt`.
2. Demo 01: `python examples/01_conteo_vehiculos/main.py --source demo --grabar --max-frames N --sin-ventana` → video anotado + CSV con cruces coherentes + `eventos.jsonl`.
3. Demo 02: mismo comando con `--zona-default` → debe generar eventos de ingreso/egreso con `duracion_seg` y snapshots.
4. Demo 03: correr sobre un video de obra (buscar clip libre con personas con/sin casco) → eventos `3a` con snapshots; verificar visualmente un snapshot.
5. Demo 04: video de muestra de vehículos de Supervision → velocidades en rango plausible (no negativas, no >200 km/h).
6. Validar que `eventos.jsonl` parsea como JSON línea a línea y que `categoria_poss` es `null` o una clave válida de `TAXONOMIA_POSS`.
7. Los modos webcam en vivo se prueban en máquina local; cada README documenta el flujo y problemas típicos (permisos de cámara, índice de dispositivo).
