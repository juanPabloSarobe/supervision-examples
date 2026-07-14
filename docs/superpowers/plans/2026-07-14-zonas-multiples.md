# Zonas múltiples (geocercas) — Demo 04 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Agregar un demo nuevo (`examples/04_zonas_multiples`) que detecta personas en N geocercas simultáneas, cada una tipificada como `segura` o `prohibida`, sin modificar el demo 02 existente.

**Architecture:** Un módulo compartido nuevo `comun/zonas.py` (persistencia, dibujo interactivo, construcción de `sv.PolygonZone`) más un `main.py` de demo que replica el esqueleto del demo 02 (YOLO de personas + tracker + loop de cuadros) iterando sobre la lista de zonas en vez de una sola. Un cambio aditivo mínimo en `comun/fuentes.py` (parámetro opcional nuevo) permite apilar varios banners de alerta.

**Tech Stack:** Python 3.13 (venv del repo), `supervision>=0.28,<0.30`, `ultralytics`, `opencv-python`. Sin frameworks de testing nuevos — el repo no usa pytest; la validación de funciones puras se hace con scripts `python -` inline (heredoc), y la validación del demo completo con la corrida headless ya establecida en los demos 01-03 (`--source demo --sin-ventana --max-frames N`).

## Global Constraints

- No modificar ningún archivo dentro de `examples/02_zona_prohibida/` (spec: Alcance).
- `categoria_poss` de zonas tipo `prohibida` fija en `"2c"` — no configurable por zona en esta iteración (spec: Fuera de alcance).
- Zonas tipo `segura`: `tipo_acto="acto_seguro"`, `categoria_poss=None`, **sin** banner de alerta (spec: pregunta 2 respondida por el usuario).
- Coordenadas de zonas siempre en normalizado 0-1 al persistir (mismo patrón que `zona.json` del demo 02).
- Cada zona necesita mínimo 3 puntos; debe existir al menos 1 zona definida antes de arrancar el video.
- Solo dos tipos de zona soportados por ahora: `"segura"`, `"prohibida"` (validado por whitelist, no hardcodeado en cada función).
- Todo comando de Python se corre con el venv activado: `source venv/bin/activate` desde la raíz del repo (`/Users/juanpablosarobe/Documents/supervision-examples`).
- El demo nuevo vive en `examples/04_zonas_multiples/` (no `05_`, no otro número — el roadmap "04 velocidad vehicular" se renumera a "05" en el README raíz).

---

## Task 1: `dibujar_banner` — parámetro `y_offset` opcional (aditivo, no rompe demos existentes)

**Files:**
- Modify: `comun/fuentes.py:138-145`

**Interfaces:**
- Produces: `dibujar_banner(frame, texto, color_bgr, y_offset=0)` — firma nueva, 100% compatible con las 3 llamadas existentes (`examples/01_conteo_vehiculos`, `02_zona_prohibida`, `03_epp` no pasan `y_offset`, así que siguen dibujando en `y=0..44` exactamente igual que antes).

- [ ] **Step 1: Escribir el chequeo que falla**

```bash
source venv/bin/activate && python - <<'EOF'
import inspect
import sys
sys.path.insert(0, ".")
from comun.fuentes import dibujar_banner

sig = inspect.signature(dibujar_banner)
assert "y_offset" in sig.parameters, "falta el parametro y_offset"
assert sig.parameters["y_offset"].default == 0, "el default debe ser 0"
print("OK task 1")
EOF
```

- [ ] **Step 2: Correr el chequeo y confirmar que falla**

Run: el comando de arriba.
Expected: `AssertionError: falta el parametro y_offset` (porque `dibujar_banner` todavía no tiene ese parámetro).

- [ ] **Step 3: Modificar `comun/fuentes.py`**

Reemplazar (líneas 138-145):

```python
def dibujar_banner(frame, texto, color_bgr):
    """Banner superior semitransparente (ALERTA / semáforo)."""
    alto_banner = 44
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (frame.shape[1], alto_banner), color_bgr, -1)
    cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, dst=frame)
    cv2.putText(frame, texto, (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                (255, 255, 255), 2, cv2.LINE_AA)
```

por:

```python
def dibujar_banner(frame, texto, color_bgr, y_offset=0):
    """Banner semitransparente (ALERTA / semáforo). `y_offset` apila varios
    banners en el mismo cuadro (usado por demos con más de una zona en
    alerta a la vez); con el default 0 se comporta igual que antes."""
    alto_banner = 44
    y0, y1 = y_offset, y_offset + alto_banner
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, y0), (frame.shape[1], y1), color_bgr, -1)
    cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, dst=frame)
    cv2.putText(frame, texto, (12, y0 + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                (255, 255, 255), 2, cv2.LINE_AA)
```

- [ ] **Step 4: Correr el chequeo y confirmar que pasa**

Run: el mismo comando del Step 1.
Expected: `OK task 1`

- [ ] **Step 5: Commit**

```bash
git add comun/fuentes.py
git commit -m "Agregar y_offset opcional a dibujar_banner para apilar alertas"
```

---

## Task 2: `comun/zonas.py` — constantes y persistencia (`guardar_zonas`, `cargar_zonas`)

**Files:**
- Create: `comun/zonas.py`

**Interfaces:**
- Consumes: nada de tareas anteriores (módulo nuevo, independiente).
- Produces:
  - `TIPOS_VALIDOS: set[str]` = `{"segura", "prohibida"}`
  - `COLORES_TIPO: dict[str, sv.Color]`
  - `ZONAS_DEFAULT_NORM: list[dict]` (2 zonas de ejemplo)
  - `guardar_zonas(path: str, zonas: list[dict], resolucion: tuple[int, int]) -> None`
  - `cargar_zonas(path: str) -> list[dict]` (lanza `ValueError` si falta un campo o el tipo es inválido)

- [ ] **Step 1: Escribir el chequeo que falla**

```bash
source venv/bin/activate && python - <<'EOF'
import sys, tempfile, os, json
sys.path.insert(0, ".")
from comun.zonas import guardar_zonas, cargar_zonas, TIPOS_VALIDOS

assert TIPOS_VALIDOS == {"segura", "prohibida"}

zonas = [
    {"nombre": "zona_segura", "tipo": "segura",
     "puntos_norm": [[0.1, 0.1], [0.4, 0.1], [0.4, 0.4], [0.1, 0.4]]},
    {"nombre": "zona_prohibida", "tipo": "prohibida",
     "puntos_norm": [[0.6, 0.1], [0.9, 0.1], [0.9, 0.4], [0.6, 0.4]]},
]
tmp = tempfile.mktemp(suffix=".json")
guardar_zonas(tmp, zonas, (1920, 1080))
cargadas = cargar_zonas(tmp)
assert cargadas == zonas, cargadas
os.remove(tmp)

# tipo invalido debe fallar
tmp2 = tempfile.mktemp(suffix=".json")
with open(tmp2, "w") as f:
    json.dump({"zonas": [{"nombre": "x", "tipo": "invalido",
                          "puntos_norm": [[0, 0], [1, 0], [1, 1]]}]}, f)
try:
    cargar_zonas(tmp2)
    raise SystemExit("cargar_zonas debio fallar con tipo invalido")
except ValueError as e:
    assert "invalido" in str(e)
os.remove(tmp2)

# menos de 3 puntos debe fallar
tmp3 = tempfile.mktemp(suffix=".json")
with open(tmp3, "w") as f:
    json.dump({"zonas": [{"nombre": "x", "tipo": "segura",
                          "puntos_norm": [[0, 0], [1, 0]]}]}, f)
try:
    cargar_zonas(tmp3)
    raise SystemExit("cargar_zonas debio fallar con <3 puntos")
except ValueError:
    pass
os.remove(tmp3)
print("OK task 2")
EOF
```

- [ ] **Step 2: Correr el chequeo y confirmar que falla**

Run: el comando de arriba.
Expected: `ModuleNotFoundError: No module named 'comun.zonas'`

- [ ] **Step 3: Crear `comun/zonas.py`**

```python
"""Zonas (geocercas) múltiples: definición interactiva, persistencia y
construcción de PolygonZone. Generaliza a N zonas tipificadas lo que
examples/02_zona_prohibida hace para una sola.

Cada zona es un dict: {"nombre": str, "tipo": "segura"|"prohibida",
"puntos_norm": [[x, y], ...]} con coordenadas normalizadas 0-1 (igual
convención que zona.json del demo 02: sobrevive un cambio de resolución).
"""

import json
from pathlib import Path

import cv2
import numpy as np
import supervision as sv

from .fuentes import desnormalizar_puntos, normalizar_puntos

COLORES_TIPO = {
    "segura": sv.Color.GREEN,
    "prohibida": sv.Color.RED,
}
TIPOS_VALIDOS = set(COLORES_TIPO)

ZONAS_DEFAULT_NORM = [
    {"nombre": "zona_segura", "tipo": "segura",
     "puntos_norm": [[0.05, 0.3], [0.45, 0.3], [0.45, 0.9], [0.05, 0.9]]},
    {"nombre": "zona_prohibida", "tipo": "prohibida",
     "puntos_norm": [[0.55, 0.3], [0.95, 0.3], [0.95, 0.9], [0.55, 0.9]]},
]


def guardar_zonas(path, zonas, resolucion):
    Path(path).write_text(json.dumps({
        "zonas": zonas,
        "resolucion_origen": list(resolucion),
    }, indent=2, ensure_ascii=False))


def cargar_zonas(path):
    """Carga y valida un archivo de zonas. Lanza ValueError con un mensaje
    que identifica la zona y el campo si algo está mal."""
    datos = json.loads(Path(path).read_text())
    zonas = datos["zonas"] if isinstance(datos, dict) else datos
    for i, zona in enumerate(zonas):
        faltantes = [c for c in ("nombre", "tipo", "puntos_norm") if c not in zona]
        if faltantes:
            raise ValueError(
                f"Zona #{i} ({zona.get('nombre', '?')!r}): faltan campos {faltantes}")
        if zona["tipo"] not in TIPOS_VALIDOS:
            raise ValueError(
                f"Zona {zona['nombre']!r}: tipo {zona['tipo']!r} invalido "
                f"(opciones: {', '.join(sorted(TIPOS_VALIDOS))})")
        if len(zona["puntos_norm"]) < 3:
            raise ValueError(
                f"Zona {zona['nombre']!r}: necesita al menos 3 puntos, "
                f"tiene {len(zona['puntos_norm'])}")
    return zonas
```

- [ ] **Step 4: Correr el chequeo y confirmar que pasa**

Run: el mismo comando del Step 1.
Expected: `OK task 2`

- [ ] **Step 5: Commit**

```bash
git add comun/zonas.py
git commit -m "Agregar comun/zonas.py: constantes y persistencia de zonas multiples"
```

---

## Task 3: `comun/zonas.py` — `crear_polygon_zones`

**Files:**
- Modify: `comun/zonas.py` (agregar al final del archivo)

**Interfaces:**
- Consumes: `COLORES_TIPO`, `desnormalizar_puntos` (Task 2 / `comun/fuentes.py` existente)
- Produces: `crear_polygon_zones(zonas: list[dict], resolucion: tuple[int, int]) -> list[dict]` — cada dict de salida es el dict de entrada **más** las claves `"zona_sv": sv.PolygonZone`, `"anotador": sv.PolygonZoneAnnotator`, `"punto_etiqueta": tuple[int, int]` (posición en píxeles para dibujar el nombre de la zona, ver Task 5).

- [ ] **Step 1: Escribir el chequeo que falla**

```bash
source venv/bin/activate && python - <<'EOF'
import sys
sys.path.insert(0, ".")
import numpy as np
import supervision as sv
from comun.zonas import crear_polygon_zones

zonas = [
    {"nombre": "zona_segura", "tipo": "segura",
     "puntos_norm": [[0.1, 0.1], [0.4, 0.1], [0.4, 0.9], [0.1, 0.9]]},
    {"nombre": "zona_prohibida", "tipo": "prohibida",
     "puntos_norm": [[0.6, 0.1], [0.9, 0.1], [0.9, 0.9], [0.6, 0.9]]},
]
resultado = crear_polygon_zones(zonas, (1000, 1000))
assert len(resultado) == 2
for z in resultado:
    assert "zona_sv" in z and "anotador" in z and "punto_etiqueta" in z
    assert isinstance(z["zona_sv"], sv.PolygonZone)
    assert isinstance(z["anotador"], sv.PolygonZoneAnnotator)

# bottom-center de esta caja cae en (250, 520): dentro de zona_segura (x:100-400,
# y:100-900), fuera de zona_prohibida (x:600-900)
det = sv.Detections(xyxy=np.array([[230., 480., 270., 520.]]))
assert resultado[0]["zona_sv"].trigger(det)[0] == True
assert resultado[1]["zona_sv"].trigger(det)[0] == False
print("OK task 3")
EOF
```

- [ ] **Step 2: Correr el chequeo y confirmar que falla**

Run: el comando de arriba.
Expected: `ImportError: cannot import name 'crear_polygon_zones' from 'comun.zonas'`

- [ ] **Step 3: Agregar `crear_polygon_zones` a `comun/zonas.py`**

Agregar al final del archivo:

```python
def crear_polygon_zones(zonas, resolucion):
    """Construye sv.PolygonZone + PolygonZoneAnnotator por cada zona.
    Devuelve una lista nueva; no modifica los dicts de entrada."""
    resultado = []
    for zona in zonas:
        poligono = desnormalizar_puntos(zona["puntos_norm"], resolucion)
        zona_sv = sv.PolygonZone(polygon=poligono,
                                 triggering_anchors=[sv.Position.BOTTOM_CENTER])
        anotador = sv.PolygonZoneAnnotator(
            zone=zona_sv, color=COLORES_TIPO[zona["tipo"]],
            thickness=2, text_scale=0.7)
        idx_top = int(np.argmin(poligono[:, 1]))
        punto_etiqueta = (int(poligono[idx_top][0]),
                          max(int(poligono[idx_top][1]) - 10, 15))
        resultado.append({**zona, "zona_sv": zona_sv, "anotador": anotador,
                          "punto_etiqueta": punto_etiqueta})
    return resultado
```

- [ ] **Step 4: Correr el chequeo y confirmar que pasa**

Run: el mismo comando del Step 1.
Expected: `OK task 3`

- [ ] **Step 5: Commit**

```bash
git add comun/zonas.py
git commit -m "Agregar crear_polygon_zones a comun/zonas.py"
```

---

## Task 4: `comun/zonas.py` — dibujo interactivo y orquestación (`obtener_zonas`)

**Files:**
- Modify: `comun/zonas.py` (agregar al final del archivo)

**Interfaces:**
- Consumes: `TIPOS_VALIDOS`, `ZONAS_DEFAULT_NORM`, `guardar_zonas` (Task 2), `normalizar_puntos` (`comun/fuentes.py` existente)
- Produces:
  - `dibujar_poligono_interactivo(frame: np.ndarray, titulo: str) -> list[tuple[int, int]]`
  - `definir_zonas_interactivo(frame: np.ndarray) -> list[dict]`
  - `obtener_zonas(args: argparse.Namespace, cap: cv2.VideoCapture, info: InfoFuente) -> list[dict]` — usa `args.zonas`, `args.zonas_default`, `args.sin_ventana`.

Esta tarea incluye funciones con UI interactiva (mouse + `input()` de consola)
que no se pueden probar con un script no interactivo. Se prueban las 2 ramas
no interactivas de `obtener_zonas` con un script, y la rama interactiva con
una verificación manual puntual (única excepción de "sin test automático" en
este plan, igual que el dibujo de zona del demo 02 tampoco lo tiene hoy).

- [ ] **Step 1: Escribir el chequeo que falla (ramas no interactivas)**

```bash
source venv/bin/activate && python - <<'EOF'
import sys, argparse, tempfile, os
sys.path.insert(0, ".")
from comun.zonas import obtener_zonas, guardar_zonas, ZONAS_DEFAULT_NORM

Args = argparse.Namespace

# rama --zonas-default
args = Args(zonas=None, zonas_default=True, sin_ventana=False)
zonas = obtener_zonas(args, cap=None, info=None)
assert zonas == ZONAS_DEFAULT_NORM

# rama --sin-ventana sin --zonas (tambien usa el default)
args2 = Args(zonas=None, zonas_default=False, sin_ventana=True)
zonas2 = obtener_zonas(args2, cap=None, info=None)
assert zonas2 == ZONAS_DEFAULT_NORM

# rama --zonas archivo
tmp = tempfile.mktemp(suffix=".json")
guardar_zonas(tmp, ZONAS_DEFAULT_NORM, (1920, 1080))
args3 = Args(zonas=tmp, zonas_default=False, sin_ventana=False)
zonas3 = obtener_zonas(args3, cap=None, info=None)
assert zonas3 == ZONAS_DEFAULT_NORM
os.remove(tmp)
print("OK task 4 (ramas no interactivas)")
EOF
```

- [ ] **Step 2: Correr el chequeo y confirmar que falla**

Run: el comando de arriba.
Expected: `ImportError: cannot import name 'obtener_zonas' from 'comun.zonas'`

- [ ] **Step 3: Agregar las 3 funciones a `comun/zonas.py`**

Agregar al final del archivo:

```python
def dibujar_poligono_interactivo(frame, titulo):
    """Congela el cuadro y deja dibujar un polígono con el mouse.
    click izquierdo = vértice, Enter confirma (mínimo 3 puntos), 'r' rehace."""
    puntos = []

    def click(evento, x, y, _flags, _param):
        if evento == cv2.EVENT_LBUTTONDOWN:
            puntos.append((x, y))

    cv2.namedWindow(titulo)
    cv2.setMouseCallback(titulo, click)
    while True:
        vista = frame.copy()
        if len(puntos) > 1:
            cv2.polylines(vista, [np.array(puntos)], False, (0, 0, 255), 2)
        for p in puntos:
            cv2.circle(vista, p, 5, (0, 0, 255), -1)
        cv2.imshow(titulo, vista)
        tecla = cv2.waitKey(30) & 0xFF
        if tecla == ord("r"):
            puntos.clear()
        elif tecla in (13, 10) and len(puntos) >= 3:
            break
    cv2.destroyWindow(titulo)
    return puntos


def _pedir_tipo():
    while True:
        tipo = input(f"Tipo ({'/'.join(sorted(TIPOS_VALIDOS))}): ").strip().lower()
        if tipo in TIPOS_VALIDOS:
            return tipo
        print(f"Tipo invalido: {tipo!r}. Opciones: {', '.join(sorted(TIPOS_VALIDOS))}")


def definir_zonas_interactivo(frame):
    """Loop: dibuja una zona, pide nombre y tipo, pregunta si sigue.
    Exige al menos 1 zona antes de devolver."""
    zonas = []
    alto, ancho = frame.shape[:2]
    while True:
        n = len(zonas) + 1
        puntos = dibujar_poligono_interactivo(
            frame, f"Dibuja zona #{n} (click=vertice, Enter=confirmar, r=rehacer)")
        nombre = input("Nombre de la zona: ").strip() or f"zona_{n}"
        tipo = _pedir_tipo()
        zonas.append({
            "nombre": nombre,
            "tipo": tipo,
            "puntos_norm": normalizar_puntos(puntos, (ancho, alto)),
        })
        if input("¿Agregar otra zona? (s/n): ").strip().lower() != "s":
            break
    return zonas


def obtener_zonas(args, cap, info):
    """Resuelve la lista de zonas según los args: --zonas archivo tiene
    prioridad; si no, --zonas-default o --sin-ventana usan el ejemplo fijo;
    si no, dispara el dibujo interactivo y guarda el resultado."""
    if args.zonas:
        return cargar_zonas(args.zonas)
    if args.zonas_default or args.sin_ventana:
        return ZONAS_DEFAULT_NORM
    ok, primer_frame = cap.read()
    if not ok:
        raise RuntimeError("No pude leer un cuadro para dibujar las zonas.")
    zonas = definir_zonas_interactivo(primer_frame)
    guardar_zonas("zonas.json", zonas, info.resolucion)
    print(f"{len(zonas)} zona(s) guardadas en zonas.json — reutilizalas con --zonas zonas.json")
    return zonas
```

- [ ] **Step 4: Correr el chequeo y confirmar que pasa**

Run: el mismo comando del Step 1.
Expected: `OK task 4 (ramas no interactivas)`

- [ ] **Step 5: Verificación manual de la rama interactiva**

Esta verificación requiere terminal con pantalla y mouse (no se puede
automatizar). Se hace en conjunto con la Task 5 (necesita `main.py` para
tener un frame real de la webcam), así que se retoma como parte del Step 5
de la Task 5 — acá alcanza con dejar comiteado el código.

- [ ] **Step 6: Commit**

```bash
git add comun/zonas.py
git commit -m "Agregar dibujo interactivo y orquestacion (obtener_zonas) a comun/zonas.py"
```

---

## Task 5: `examples/04_zonas_multiples/main.py`

**Files:**
- Create: `examples/04_zonas_multiples/main.py`

**Interfaces:**
- Consumes:
  - `comun.RegistroEventos` (existente, sin cambios)
  - `comun.fuentes.{abrir_fuente, agregar_argumentos_comunes, crear_sink, crear_tracker, dibujar_banner, dibujar_fps, iterar_frames}` (existente; `dibujar_banner` con la firma nueva de Task 1)
  - `comun.zonas.{crear_polygon_zones, obtener_zonas}` (Tasks 2-4)
- Produces: el demo ejecutable `python main.py`.

- [ ] **Step 1: Crear `examples/04_zonas_multiples/main.py`**

```python
"""Demo 04 — Zonas múltiples (geocercas segura/prohibida).

Soporta N zonas simultáneas, cada una tipificada como "segura" o
"prohibida". Las zonas "prohibida" generan alerta en pantalla y un evento
acto_inseguro (categoria_poss 2c); las "segura" solo quedan registradas
como acto_seguro, sin alerta visual.

Uso típico:
    python main.py                          # dibujás N zonas con el mouse
    python main.py --zonas zonas.json       # reutiliza zonas ya dibujadas
    python main.py --source demo --zonas-default --sin-ventana --grabar --max-frames 300
"""

import argparse
import sys
import time
from pathlib import Path

import cv2
import supervision as sv
from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from comun import RegistroEventos
from comun.fuentes import (abrir_fuente, agregar_argumentos_comunes,
                           crear_sink, crear_tracker, dibujar_banner,
                           dibujar_fps, iterar_frames)
from comun.zonas import crear_polygon_zones, obtener_zonas

TIPOS_ZONA = {
    "segura":    {"tipo_acto": "acto_seguro",   "categoria_poss": None},
    "prohibida": {"tipo_acto": "acto_inseguro", "categoria_poss": "2c"},
}


def parsear_args():
    parser = argparse.ArgumentParser(description=__doc__)
    agregar_argumentos_comunes(parser)
    parser.add_argument("--zonas", default=None,
                        help="archivo zonas.json con zonas ya definidas")
    parser.add_argument("--zonas-default", action="store_true",
                        help="usa 2 zonas de ejemplo, segura y prohibida (modo headless)")
    parser.add_argument("--confirmar-frames", type=int, default=5,
                        help="cuadros seguidos para confirmar ingreso/egreso "
                             "(histéresis, default: 5)")
    parser.add_argument("--modelo", default="yolov8n.pt")
    return parser.parse_args()


def main():
    args = parsear_args()
    modelo = YOLO(args.modelo)
    clase_persona = [k for k, v in modelo.names.items() if v == "person"]

    from supervision.assets import VideoAssets
    cap, info = abrir_fuente(args.source, asset_demo=VideoAssets.PEOPLE_WALKING)
    print(f"Fuente: {info.descripcion} ({info.ancho}x{info.alto} @ {info.fps:.0f} FPS)")

    zonas_def = obtener_zonas(args, cap, info)
    zonas = crear_polygon_zones(zonas_def, info.resolucion)
    print("Zonas activas: " + ", ".join(f"{z['nombre']} ({z['tipo']})" for z in zonas))

    seguir = crear_tracker()
    anot_caja = sv.BoxAnnotator(thickness=2)
    anot_etiqueta = sv.LabelAnnotator(text_scale=0.5)

    registro = RegistroEventos(demo="04_zonas_multiples")
    # Histéresis por zona y por track: frames_dentro[nombre_zona][tid]
    frames_dentro = {z["nombre"]: {} for z in zonas}
    frames_fuera = {z["nombre"]: {} for z in zonas}
    sink = crear_sink(info) if args.grabar else None
    t_proc = time.time()
    fps_medido = 0.0
    t_seg = None

    try:
        if sink:
            sink.__enter__()
        for frame_idx, t_seg, frame in iterar_frames(cap, info, args.max_frames):
            resultado = modelo(frame, conf=args.conf, classes=clase_persona,
                               verbose=False)[0]
            detecciones = seguir(sv.Detections.from_ultralytics(resultado))

            zonas_en_alerta = []
            for zona in zonas:
                nombre, tipo = zona["nombre"], zona["tipo"]
                info_tipo = TIPOS_ZONA[tipo]
                en_zona = zona["zona_sv"].trigger(detecciones)
                d_dentro, d_fuera = frames_dentro[nombre], frames_fuera[nombre]

                tids_frame = set()
                for tid, dentro in zip(detecciones.tracker_id, en_zona):
                    tid = int(tid)
                    tids_frame.add(tid)
                    clave = (nombre, tid)
                    if dentro:
                        d_fuera.pop(tid, None)
                        d_dentro[tid] = d_dentro.get(tid, 0) + 1
                        if d_dentro[tid] == args.confirmar_frames:
                            registro.ingreso(
                                clave,
                                f"Persona (track {tid}) ingresó a la zona "
                                f"'{nombre}' ({tipo})",
                                categoria_poss=info_tipo["categoria_poss"],
                                tipo_acto=info_tipo["tipo_acto"],
                                tracker_id=tid, t_seg=t_seg, frame_idx=frame_idx,
                                datos={"zona": nombre, "tipo_zona": tipo},
                                snapshot=frame,
                            )
                    else:
                        d_dentro.pop(tid, None)
                        d_fuera[tid] = d_fuera.get(tid, 0) + 1
                        if d_fuera[tid] >= args.confirmar_frames:
                            registro.egreso(
                                clave,
                                f"Persona (track {tid}) salió de la zona '{nombre}'",
                                t_seg=t_seg, frame_idx=frame_idx,
                                datos={"zona": nombre, "tipo_zona": tipo},
                            )
                for tid in [t for t in d_dentro if t not in tids_frame]:
                    d_dentro.pop(tid)
                    registro.egreso(
                        (nombre, tid), f"Persona (track {tid}) salió del cuadro",
                        t_seg=t_seg, frame_idx=frame_idx,
                        datos={"zona": nombre, "tipo_zona": tipo})

                if tipo == "prohibida":
                    confirmados = sum(1 for c in d_dentro.values()
                                      if c >= args.confirmar_frames)
                    if confirmados:
                        zonas_en_alerta.append((nombre, confirmados))

            etiquetas = [f"#{tid}" for tid in detecciones.tracker_id]
            frame = anot_caja.annotate(frame, detecciones)
            frame = anot_etiqueta.annotate(frame, detecciones, labels=etiquetas)
            for zona in zonas:
                frame = zona["anotador"].annotate(frame)
                cv2.putText(frame, zona["nombre"], zona["punto_etiqueta"],
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2,
                           cv2.LINE_AA)

            for i, (nombre, n) in enumerate(zonas_en_alerta):
                dibujar_banner(frame, f"ALERTA: '{nombre}' ({n} persona/s)",
                               (0, 0, 200), y_offset=i * 46)

            ahora = time.time()
            fps_medido = 0.9 * fps_medido + 0.1 * (1.0 / max(ahora - t_proc, 1e-6))
            t_proc = ahora
            dibujar_fps(frame, fps_medido)

            if sink:
                sink.write_frame(frame)
            if not args.sin_ventana:
                cv2.imshow("Demo 04 - Zonas multiples (q para salir)", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    finally:
        if sink:
            sink.__exit__(None, None, None)
        cap.release()
        cv2.destroyAllWindows()
        registro.cerrar(t_seg=t_seg)

    print("\nResumen de eventos:", registro.resumen())
    print(f"Registro: {registro.dir_salida / 'eventos.jsonl'} + snapshots")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Correr la prueba headless (equivalente al "test" de este demo)**

```bash
cd examples/04_zonas_multiples
source ../../venv/bin/activate
python main.py --source demo --zonas-default --sin-ventana --grabar --max-frames 300
```

Expected: exit code 0, se imprime `Zonas activas: zona_segura (segura), zona_prohibida (prohibida)`, y al final `Resumen de eventos: {...}` con al menos una entrada `('ingreso', '-')` (zona segura, sin categoría) o `('ingreso', '2c')` (zona prohibida) según si el video de gente caminando cruza alguna zona default.

- [ ] **Step 3: Verificar el contenido de `salida/eventos.jsonl`**

```bash
python - <<'EOF'
import json
with open("salida/eventos.jsonl") as f:
    eventos = [json.loads(l) for l in f]
assert eventos, "no se genero ningun evento"
tipos_acto = {e["tipo_acto"] for e in eventos if e["tipo_acto"]}
print("tipo_acto presentes:", tipos_acto)
for e in eventos:
    if e["datos"].get("tipo_zona") == "segura" if "datos" in e else False:
        assert e["categoria_poss"] is None
print("OK Task 5 Step 3")
EOF
```

Expected: `OK Task 5 Step 3` (nota: `tipos_acto` puede tener solo uno de los dos si el video no cruza ambas zonas — no es un fallo, es evidencia de qué zona atravesó la gente en ese clip).

- [ ] **Step 4: Volver a la raíz del repo**

```bash
cd ../..
```

- [ ] **Step 5: Verificación manual en vivo (retoma la Task 4, Step 5)**

Con webcam conectada, desde `examples/04_zonas_multiples`:
```bash
python main.py
```
Dibujar 2 zonas (una "segura", una "prohibida"), confirmar que:
- El nombre de cada zona se ve dibujado sobre el polígono en el video.
- Al pararse dentro de la prohibida: aparece el banner rojo `ALERTA: '<nombre>' (...)`.
- Al pararse dentro de la segura: **no** aparece ningún banner.
- `q` cierra la ventana; `zonas.json` queda guardado en el directorio del demo.

- [ ] **Step 6: Commit**

```bash
git add examples/04_zonas_multiples/main.py
git commit -m "Agregar demo 04: zonas multiples (geocercas segura/prohibida)"
```

---

## Task 6: `examples/04_zonas_multiples/README.md`

**Files:**
- Create: `examples/04_zonas_multiples/README.md`

**Interfaces:**
- Consumes: nada (documentación).

- [ ] **Step 1: Crear el README**

```markdown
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
```

- [ ] **Step 2: Commit**

```bash
git add examples/04_zonas_multiples/README.md
git commit -m "Agregar README del demo 04 (zonas multiples)"
```

---

## Task 7: Actualizar `README.md` raíz (tabla de demos + roadmap)

**Files:**
- Modify: `README.md` (tabla de demos, ~línea 23; sección Roadmap, ~línea 159)

**Interfaces:**
- Consumes: nada (documentación).

- [ ] **Step 1: Reemplazar la fila de la tabla de demos**

Buscar esta línea en la tabla (sección "## Demos"):

```markdown
| 04 — Velocidad vehicular | Exceso de velocidad en locación | 7a | `ViewTransformer` (*roadmap*) |
```

Reemplazar por:

```markdown
| [04 — Zonas múltiples](examples/04_zonas_multiples/) | Persona en zona segura / prohibida (geocercas simultáneas) | 2c (prohibida) | `PolygonZone` × N + tipificación segura/prohibida |
```

- [ ] **Step 2: Renumerar el roadmap**

Buscar en la sección "## Roadmap":

```markdown
- Demo 04: velocidad vehicular con calibración de perspectiva.
```

Reemplazar por:

```markdown
- Demo 05: velocidad vehicular con calibración de perspectiva.
```

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "Documentar demo 04 (zonas multiples) en el README raiz, renumerar roadmap"
```

---

## Self-Review Notes (completado durante la escritura del plan)

- **Cobertura del spec:** arquitectura (Tasks 2-5), mapeo tipo→evento (Task 5),
  flujo de datos (Task 5), CLI (Task 5), manejo de errores (Task 2 valida
  `cargar_zonas`; Task 4 valida tipo en el prompt interactivo y exige ≥1
  zona), testing (Task 5 Steps 2-3), UI (nombre de zona dibujado y banner
  apilable — Task 1 + Task 5) — todo cubierto.
- **Desviación menor del spec, corregida acá:** el spec decía
  `PolygonZoneAnnotator(..., label=nombre_zona)`, pero `label` no existe en
  la firma real de `supervision.PolygonZoneAnnotator` (verificado con
  `inspect.signature` contra la versión instalada). Se resolvió dibujando
  el nombre con `cv2.putText` en `punto_etiqueta` (Task 3 + Task 5) en vez
  de un parámetro inexistente.
- **Consistencia de tipos:** `zonas: list[dict]` con claves
  `{nombre, tipo, puntos_norm}` es el mismo shape desde que sale de
  `definir_zonas_interactivo`/`cargar_zonas` (Task 2/4) hasta que entra a
  `crear_polygon_zones` (Task 3) y se usa en `main.py` (Task 5) — sin
  renombres a mitad de camino.
