# Trabajo remoto sobre este repositorio

"Trabajo remoto" acá significa dos cosas distintas, y las dos están resueltas:

1. **Desarrollar y verificar el código sin estar frente a la máquina del
   showcase** — desde una notebook cualquiera, un servidor, o una sesión de
   [Claude Code en la web](https://code.claude.com/docs/en/claude-code-on-the-web)
   iniciada desde el teléfono. Sin webcam y sin pantalla.
2. **Operar los demos contra cámaras que están en otro lado** — leyendo el
   CCTV existente por RTSP (eso ya está documentado en el
   [README principal](../README.md#reutilizar-las-cámaras-que-ya-existen-rtsp)).

Este documento cubre el punto 1: cómo trabajar el repo de forma remota y
verificar que todo funciona **sin webcam ni display**, que es exactamente el
entorno de un contenedor remoto o de CI.

## El principio: todo demo corre headless

Todos los demos comparten los mismos flags de `comun/fuentes.py`, y la
combinación que importa para trabajo remoto es:

| Flag | Qué resuelve en remoto |
|---|---|
| `--source demo` | No hay webcam: usa un video de muestra que se descarga solo |
| `--sin-ventana` | No hay display: suprime la ventana de OpenCV |
| `--max-frames N` | La corrida termina sola (no hay nadie que apriete `q`) |
| `--grabar` | Deja el video anotado en `salida/` como evidencia revisable |
| `--zona-default` / `--zonas-default` | Demos 02 y 04: zona fija sin dibujo interactivo con el mouse |

Además, `iterar_frames()` usa **tiempo de video** (no reloj de pared) cuando
la fuente es un archivo, así los eventos y `duracion_seg` son
**determinísticos**: la misma corrida da el mismo resultado en cualquier
máquina.

## Tres niveles de verificación remota

Ordenados por lo que exigen del entorno — cada nivel sirve aunque el
siguiente no esté disponible:

### Nivel 1 — Sintaxis (no necesita ni instalar dependencias)

```bash
python -m py_compile comun/*.py examples/*/main.py verificar_contrato.py
```

### Nivel 2 — Contrato de eventos (necesita `pip install`, no necesita red después)

```bash
pip install -r requirements.txt
python verificar_contrato.py
```

`verificar_contrato.py` ejercita el corazón compartido de los demos con una
trayectoria sintética (una "persona" que camina de la zona segura a la
prohibida): persistencia de zonas, `PolygonZone` con ancla en el punto de
apoyo, pares ingreso/egreso con `duracion_seg`, categorías POSS válidas,
JSONL que parsea, CSV y snapshot de evidencia. **No descarga nada**: no
requiere pesos YOLO ni videos de muestra.

### Nivel 3 — Demos completos con video de muestra (necesita red abierta)

```bash
python examples/01_conteo_vehiculos/main.py --source demo --sin-ventana --max-frames 300
python examples/02_zona_prohibida/main.py   --source demo --zona-default --sin-ventana --max-frames 300
python examples/04_zonas_multiples/main.py  --source demo --zonas-default --sin-ventana --max-frames 300
```

La primera corrida descarga los pesos YOLO (~6 MB, de GitHub Releases de
ultralytics) y el video de muestra (~50 MB, de `media.roboflow.com`).
**Atención en entornos con política de red restringida**: si la red solo
permite gestores de paquetes (el caso típico de un contenedor remoto
seguro), esas dos descargas fallan — `pip install` funciona pero
`--source demo` no. En ese caso el nivel 2 es el techo de lo verificable en
remoto, y es suficiente para validar cambios en `comun/` y en la lógica de
eventos; los demos completos se verifican en una máquina con red abierta.

Qué mirar al terminar una corrida de nivel 3:

- El resumen por consola (totales por dirección/zona).
- `salida/eventos.jsonl` — cada línea parsea como JSON y `categoria_poss`
  es `null` o una clave válida de la taxonomía.
- `salida/registro.csv` y los snapshots `salida/eventos/ev_*.jpg` — la
  evidencia visual se revisa sin haber visto la corrida en vivo.
- Con `--grabar`, `salida/video_anotado.mp4` muestra exactamente lo que
  habría mostrado la ventana.

## Claude Code en la web: el repo desde el teléfono

Este repo se puede trabajar desde una sesión remota de Claude Code (web o
app): la sesión clona el repo en un contenedor efímero, desarrolla en una
rama `claude/...`, verifica con los niveles de arriba, y commitea y pushea.
El PR se revisa después desde GitHub, con calma.

Qué funciona en ese entorno y qué no:

| | |
|---|---|
| ✅ Editar código y correr los niveles 1 y 2 | Es un Linux sin display: aplica tal cual |
| ⚠️ Nivel 3 (pesos + video de muestra) | Depende de la política de red del entorno (ver arriba) |
| ❌ Webcam / ventana en vivo | No hay cámara ni display: los modos en vivo se ensayan en máquina local |
| ❌ Dibujo interactivo de zonas | Requiere mouse y ventana: usar `--zona-default`/`--zonas-default` o un archivo de zonas versionado |

La división de trabajo que queda cómoda: **lo remoto verifica la lógica**
(pipeline, eventos, contratos JSON), **lo local ensaya el vivo** (luz real,
casco real, webcam real — como pide el guion del showcase).

## Ejemplo real de una sesión remota

Esta verificación se corrió el 2026-07-20 en un contenedor remoto de Claude
Code (Linux, solo CPU, sin webcam ni display, red limitada a gestores de
paquetes — es decir, el peor caso: nivel 3 no disponible):

```text
$ python -m py_compile comun/*.py examples/*/main.py
OK: sintaxis válida en todos los módulos

$ python verificar_contrato.py
[ok] zonas: guardar/cargar/construir 2 zonas @ 640x480
[ok] eventos: 4 líneas JSONL válidas, CSV con 4 filas, snapshot presente
     ingreso  7@zona_segura      cat=None  dur=None
     egreso   7@zona_segura      cat=None  dur=1.1
     ingreso  7@zona_prohibida   cat=2c    dur=None
     egreso   7@zona_prohibida   cat=2c    dur=1.5
[ok] contrato de eventos íntegro
```

La forma del resultado es la que importa: la zona segura genera eventos
neutros (`cat=None` — no ensucia la estadística de observaciones), la
prohibida genera `2c` con `acto_inseguro`, cada egreso lleva su duración, y
queda un snapshot como evidencia. Ese es el contrato que consume el tablero
incident-free.

Dato de la misma sesión: `pip install` avisó que `supervision 0.29.1 no
provee el extra 'assets'`. Es inofensivo hoy — `supervision.assets` sigue
siendo importable, solo desapareció el extra de pip — pero es otro motivo
para revisar la banda de versiones de `requirements.txt` antes del salto a
0.30 (junto con la deprecación de `sv.ByteTrack` ya anotada ahí).
