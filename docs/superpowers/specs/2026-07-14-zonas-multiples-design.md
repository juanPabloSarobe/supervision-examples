# Zonas múltiples (geocercas) — Demo 04

## Contexto

El demo 02 (`examples/02_zona_prohibida`) soporta **una sola** zona de riesgo:
se dibuja un polígono con el mouse, y cuando una persona entra se dispara una
alerta y un evento con `categoria_poss=2c` fijo.

Se pidió un demo nuevo que soporte **múltiples geocercas simultáneas**, cada
una con un tipo (`segura` / `prohibida`), detectando por separado cuándo una
persona está en cada una. Ejemplo de uso: una zona segura (vereda señalizada)
y una zona prohibida (radio de giro de una máquina) en el mismo cuadro.

## Alcance

- Demo nuevo: `examples/04_zonas_multiples/` (no se modifica el demo 02).
- Módulo compartido nuevo: `comun/zonas.py`.
- Soporta **N zonas** (no solo 2), cada una de tipo `segura` o `prohibida`.
- Definición de zonas: dibujo interactivo con el mouse (loop: dibujar →
  nombrar → tipificar → ¿otra más?), persistido en un archivo `zonas.json`
  reutilizable. También modo headless con 2 zonas de ejemplo
  (`--zonas-default`).

### Fuera de alcance (explícito)

- No se toca `examples/02_zona_prohibida` de ninguna forma.
- La categoría POSS de las zonas "prohibida" queda **fija en `2c`** (no
  configurable por zona en esta iteración).
- La zona "segura" **no** genera alerta visual ni interactúa con la lógica de
  la zona prohibida (son independientes; no hay regla combinada tipo "alerta
  solo si está en prohibida Y no en segura").
- Solo dos tipos de zona por ahora (`segura`, `prohibida`) — el diseño no
  cierra la puerta a agregar un tercer tipo más adelante, pero no se
  implementa ahora.

## Diseño

### Arquitectura

```
comun/zonas.py                          <- nuevo, compartido
examples/04_zonas_multiples/
  main.py                               <- nuevo
  README.md                             <- nuevo
examples/02_zona_prohibida/main.py      <- SIN CAMBIOS
comun/eventos.py                        <- SIN CAMBIOS (ya soporta esto)
```

### `comun/zonas.py`

1. `dibujar_poligono_interactivo(frame, titulo)` — dibujo con mouse
   (click=vértice, Enter confirma con mínimo 3 puntos, `r` rehace).
   Reimplementación local de la función equivalente que ya existe adentro de
   `examples/02_zona_prohibida/main.py` — se duplica a propósito (~25
   líneas) para no crear una dependencia del demo 02 hacia este módulo nuevo
   y así no tocarlo ni indirectamente.

2. `definir_zonas_interactivo(frame) -> list[dict]` — loop: dibuja una zona,
   pregunta por consola `nombre` y `tipo` (reintenta si el tipo no es
   `segura`/`prohibida`), pregunta si agregar otra. Exige al menos 1 zona.
   Devuelve `[{"nombre": str, "tipo": str, "puntos_norm": [[x,y], ...]}, ...]`.

3. `cargar_zonas(path) -> list[dict]` / `guardar_zonas(path, zonas, resolucion)`
   — persistencia JSON, análoga a `zona.json` del demo 02 pero como lista.
   `cargar_zonas` valida estructura (ver "Manejo de errores").

4. `obtener_zonas(args, cap, info) -> list[dict]` — orquesta: `--zonas
   archivo` carga de archivo; `--zonas-default` o `--sin-ventana` sin
   `--zonas` usa 2 zonas de ejemplo (rectángulo izquierdo "segura",
   rectángulo derecho "prohibida"); si no, dispara
   `definir_zonas_interactivo` y guarda el resultado en `zonas.json`.

5. `crear_polygon_zones(zonas, resolucion) -> list[dict]` — para cada zona,
   desnormaliza los puntos y construye `sv.PolygonZone` +
   `sv.PolygonZoneAnnotator` (color verde para `segura`, rojo para
   `prohibida`), devolviendo cada zona enriquecida con esos objetos.

### Mapeo tipo de zona → evento

Constante en `examples/04_zonas_multiples/main.py` (es lógica específica de
este demo, no pertenece a `comun/`):

```python
TIPOS_ZONA = {
    "segura":    {"tipo_acto": "acto_seguro",   "categoria_poss": None, "color": sv.Color.GREEN},
    "prohibida": {"tipo_acto": "acto_inseguro", "categoria_poss": "2c", "color": sv.Color.RED},
}
```

### `examples/04_zonas_multiples/main.py`

Mismo esqueleto que el demo 02 (YOLO de personas + tracker + loop de
cuadros), pero itera la lista de zonas en cada cuadro en vez de usar una
sola. La histéresis por track pasa de un dict simple a uno anidado por zona:
`frames_dentro[nombre_zona][tid]` / `frames_fuera[nombre_zona][tid]`.

`comun/eventos.py` (`RegistroEventos`) no requiere cambios: ya acepta una
`clave` arbitraria — se usa `(nombre_zona, tid)` — y `categoria_poss`/
`tipo_acto` por evento, que es exactamente lo que hace falta para que cada
zona logee distinto.

### Flujo de datos (por cuadro)

```
frame → YOLO (personas) → tracker (IDs)
      → por cada zona: zona.trigger(detecciones) → histéresis (zona, tid)
      → RegistroEventos.ingreso/egreso(clave=(zona,tid),
            tipo_acto/categoria_poss según TIPOS_ZONA[tipo])
      → anotación: todas las zonas se dibujan siempre (verde/rojo);
        banner "ALERTA" solo si hay gente confirmada en alguna zona
        "prohibida"
```

Los tracks que desaparecen del cuadro generan egreso automático por cada
zona en la que estaban (igual que el demo 02, pero multiplicado por zona).

**Detalle de UI (para evitar ambigüedad):** cada `PolygonZoneAnnotator` se
crea con `label=nombre_zona` (se ve el nombre de cada zona dibujado en el
video, no solo el conteo). El banner de alerta lista las zonas prohibidas
con gente adentro, ej. `ALERTA: 'zona_prohibida' (1 persona)` — si hay
violación en más de una zona prohibida a la vez, una línea de banner por
zona.

### CLI

```bash
python main.py                          # dibujás zonas con el mouse (loop), se guardan en zonas.json
python main.py --zonas zonas.json       # reutiliza zonas ya dibujadas
python main.py --source demo --zonas-default --sin-ventana --grabar --max-frames 300
```

Flags nuevos: `--zonas <archivo>`, `--zonas-default`. Se mantienen
`--confirmar-frames` (default 5) y `--modelo` (default `yolov8n.pt`). El
resto (`--source`, `--grabar`, `--sin-ventana`, `--max-frames`, `--conf`)
vienen de `agregar_argumentos_comunes` sin cambios.

### Manejo de errores

- `cargar_zonas`: valida que cada zona tenga `nombre`, `tipo` (debe ser una
  clave de `TIPOS_ZONA`) y al menos 3 `puntos_norm`. Si falta algo o el tipo
  es inválido, error claro indicando qué zona y qué campo.
- Dibujo interactivo: reintenta el prompt de tipo si no es `segura` ni
  `prohibida`; exige al menos 1 zona antes de continuar.
- Errores de cámara/fuente: reutiliza `abrir_fuente` sin cambios.

### Testing

- Prueba headless determinística (la que se documenta en el README del demo
  para validar sin cámara):
  ```bash
  python main.py --source demo --zonas-default --sin-ventana --grabar --max-frames 300
  ```
  Usa el mismo asset `PEOPLE_WALKING` que el demo 02, con las 2 zonas
  default. Se verifica que `salida/eventos.jsonl` tenga eventos con
  `tipo_acto=acto_seguro` (zona segura, `categoria_poss=null`) y
  `tipo_acto=acto_inseguro` + `categoria_poss=2c` (zona prohibida).
- Prueba manual en vivo con webcam: dibujar 2 zonas, caminar por cada una,
  confirmar que la prohibida dispara el banner de ALERTA y la segura no, y
  que el csv/jsonl categoriza cada una correctamente.
