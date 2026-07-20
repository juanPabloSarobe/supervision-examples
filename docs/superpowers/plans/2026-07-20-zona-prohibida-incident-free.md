# Integración incident-free en Demo 02 (zona prohibida) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cuando una persona permanece más de 5 s (configurable) en la zona prohibida del demo 02, enviar una observación categoría POSS 2c al dashboard incident-free, reutilizando el mecanismo del demo 03.

**Architecture:** Se generaliza `ClienteIncidentFree` (`comun/incident_free.py`) con un método `enviar_observacion()` parametrizado en categoría/sub-ítem; `enviar_sin_casco()` queda como wrapper que produce el payload idéntico al actual. El demo 02 suma flags espejo del 03 y un bloque en el loop que usa `registro.segundos_abierto()` para disparar la observación con el frame anotado como evidencia.

**Tech Stack:** Python 3 (venv en `venv/`), OpenCV, supervision, requests, pytest (nuevo, dev).

**Spec:** `docs/superpowers/specs/2026-07-20-zona-prohibida-incident-free-design.md`

## Global Constraints

- Código, comentarios y docstrings en español, siguiendo el estilo existente del repo (nombres en español, líneas ≤ ~79 chars).
- El payload que produce `enviar_sin_casco()` debe ser **idéntico** al del código actual (mismos campos y valores; solo `fecha_obs` varía por el reloj).
- Si el dashboard no está corriendo, el demo debe seguir funcionando: el POST falla, se loguea y el evento queda en el registro local.
- El POST corre en hilo daemon (`en_hilo=True` default) para no congelar el video.
- Intérprete: usar `venv/bin/python` (el venv del repo). Los demos se corren desde su propia carpeta (`examples/02_zona_prohibida/`).
- Umbral default del demo 02: `--alerta-seg 5.0`. Categoría del payload: `categoria=2`, `subitem="c"`.

---

### Task 1: Generalizar `ClienteIncidentFree` con `enviar_observacion()`

**Files:**
- Modify: `comun/incident_free.py:62-110` (reemplaza `enviar_sin_casco` por tres métodos)
- Modify: `requirements.txt` (agrega pytest como dependencia de desarrollo)
- Test: `tests/test_incident_free.py` (nuevo)

**Interfaces:**
- Consumes: `ClienteIncidentFree.__init__(ruta_config)`, `self.config`, `self.reporter_hash`, `self._post(payload)`, `PRIORIDAD_POR_SEVERIDAD` (ya existentes, sin cambios).
- Produces:
  - `enviar_observacion(descripcion, *, categoria: int, subitem: str, num_personas=1, snapshot=None, duracion_seg=None, acciones_correctivas=None, fuente=None, en_hilo=True)` → `None` si `en_hilo`, si no el dict de respuesta de `_post`. **Task 2 llama a este método.**
  - `enviar_sin_casco(descripcion, *, num_personas=1, snapshot=None, duracion_seg=None, en_hilo=True)` → wrapper, misma firma pública que hoy (el demo 03 no se toca).
  - `_armar_payload(...)` → dict payload (interno, usado por los tests).

- [ ] **Step 1: Instalar pytest y registrarlo en requirements.txt**

```bash
/Users/juanpablosarobe/Documents/supervision-examples/venv/bin/pip install "pytest>=8"
```

Agregar al final de `requirements.txt`:

```
# Tests (desarrollo)
pytest>=8
```

- [ ] **Step 2: Escribir los tests que fallan**

Crear `tests/test_incident_free.py`:

```python
"""Tests del cliente incident-free: armado de payload sin red.

Se prueba ``_armar_payload`` directo y el wrapper con ``_post`` stubbeado
(``en_hilo=False``), así no hace falta el dashboard corriendo.
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comun.incident_free import ClienteIncidentFree


def crear_cliente():
    # ruta inexistente -> usa CONFIG_DEFAULT (datos simulados de demo)
    return ClienteIncidentFree(ruta_config="no-existe.json")


def test_payload_generico_zona_prohibida():
    cliente = crear_cliente()
    payload = cliente._armar_payload(
        "Cámara: persona (track 7) en zona prohibida 'zona_riesgo'",
        categoria=2, subitem="c", num_personas=1, snapshot=None,
        duracion_seg=6.2, acciones_correctivas=None,
        fuente="supervision-examples/02_zona_prohibida",
    )
    obs = payload["observacion"]
    assert obs["categoria"] == 2
    assert obs["subitem"] == "c"
    assert obs["canal"] == "camara"
    assert obs["tipo"] == "inseguro"
    assert "incumplimiento sostenido 6 s" in obs["observacion"]
    assert obs["prioridad"] == "rojo"  # severidad 3 en CONFIG_DEFAULT
    raw = json.loads(obs["raw_llm_json"])
    assert raw["fuente"] == "supervision-examples/02_zona_prohibida"
    assert raw["duracion_seg"] == 6.2
    assert "foto_base64" not in payload


def test_wrapper_sin_casco_mantiene_payload_del_demo_03():
    cliente = crear_cliente()
    capturados = []
    cliente._post = lambda payload: capturados.append(payload)
    cliente.enviar_sin_casco(
        "Cámara: persona sin casco (track 3) en zona operativa",
        num_personas=1, duracion_seg=10.4, en_hilo=False,
    )
    obs = capturados[0]["observacion"]
    assert obs["categoria"] == 3
    assert obs["subitem"] == "a"
    assert "incumplimiento sostenido 10 s" in obs["observacion"]
    assert obs["acciones_correctivas"] == (
        "Alerta automática del sistema de visión; aviso al supervisor "
        "de turno"
    )
    raw = json.loads(obs["raw_llm_json"])
    assert raw["fuente"] == "supervision-examples/03_epp"


def test_snapshot_viaja_como_foto_base64():
    cliente = crear_cliente()
    imagen = np.zeros((32, 32, 3), dtype=np.uint8)
    payload = cliente._armar_payload(
        "test", categoria=2, subitem="c", num_personas=1, snapshot=imagen,
        duracion_seg=None, acciones_correctivas=None, fuente=None,
    )
    assert payload["foto_mime"] == "image/jpeg"
    assert payload["observacion"]["origen"] == "foto"
    assert len(payload["foto_base64"]) > 0
```

- [ ] **Step 3: Correr los tests y verificar que fallan**

```bash
cd /Users/juanpablosarobe/Documents/supervision-examples
venv/bin/python -m pytest tests/test_incident_free.py -v
```

Expected: 2 failed, 1 passed —
- `test_payload_generico_zona_prohibida` y `test_snapshot_viaja_como_foto_base64` fallan con `AttributeError: 'ClienteIncidentFree' object has no attribute '_armar_payload'`;
- `test_wrapper_sin_casco_mantiene_payload_del_demo_03` **ya pasa** con el código actual: es el test de regresión que documenta el payload de hoy y garantiza que la generalización no lo cambie.

- [ ] **Step 4: Implementar la generalización**

En `comun/incident_free.py`, reemplazar el método `enviar_sin_casco` completo (líneas 62–110, desde `def enviar_sin_casco` hasta antes de `def _post`) por estos tres métodos:

```python
    def enviar_observacion(self, descripcion, *, categoria, subitem,
                           num_personas=1, snapshot=None, duracion_seg=None,
                           acciones_correctivas=None, fuente=None,
                           en_hilo=True):
        """Arma y envía una observación genérica de cámara.

        ``categoria``/``subitem`` son los de la tarjeta POSS (ej.: 3/"a" =
        EPP cabeza, 2/"c" = atrapado dentro/sobre/entre). ``snapshot`` es
        el cuadro anotado (BGR); viaja como foto de evidencia. Con
        ``en_hilo`` el POST no bloquea el loop de video; el resultado
        (folio o error) se informa por consola cuando llega.
        """
        payload = self._armar_payload(
            descripcion, categoria=categoria, subitem=subitem,
            num_personas=num_personas, snapshot=snapshot,
            duracion_seg=duracion_seg,
            acciones_correctivas=acciones_correctivas, fuente=fuente,
        )
        if en_hilo:
            threading.Thread(target=self._post, args=(payload,),
                             daemon=True).start()
            return None
        return self._post(payload)

    def enviar_sin_casco(self, descripcion, *, num_personas=1, snapshot=None,
                         duracion_seg=None, en_hilo=True):
        """Wrapper de compatibilidad del demo 03 (categoría 3a, EPP cabeza)."""
        return self.enviar_observacion(
            descripcion, categoria=3, subitem="a",
            num_personas=num_personas, snapshot=snapshot,
            duracion_seg=duracion_seg,
            fuente="supervision-examples/03_epp", en_hilo=en_hilo,
        )

    def _armar_payload(self, descripcion, *, categoria, subitem,
                       num_personas, snapshot, duracion_seg,
                       acciones_correctivas, fuente):
        severidad = int(self.config["severidad"])
        detalle = descripcion
        if duracion_seg is not None:
            detalle += f" — incumplimiento sostenido {duracion_seg:.0f} s"
        if acciones_correctivas is None:
            acciones_correctivas = ("Alerta automática del sistema de "
                                    "visión; aviso al supervisor de turno")
        payload = {
            "reporter_hash": self.reporter_hash,
            "observacion": {
                "canal": "camara",
                "observacion": detalle,
                "lugar": self.config["lugar"],
                "servicio_obra": self.config["servicio_obra"],
                "fecha_obs": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "tipo": "inseguro",
                "categoria": int(categoria),
                "subitem": subitem,
                "personal": self.config["personal"],
                "num_personas": int(num_personas),
                "severidad": severidad,
                "prioridad": PRIORIDAD_POR_SEVERIDAD[severidad],
                "acciones_correctivas": acciones_correctivas,
                "raw_llm_json": json.dumps({
                    "fuente": fuente,
                    "camara_id": self.config["camara_id"],
                    "duracion_seg": duracion_seg,
                }),
            },
        }
        if snapshot is not None:
            ok, jpg = cv2.imencode(".jpg", snapshot,
                                   [cv2.IMWRITE_JPEG_QUALITY, 85])
            if ok:
                payload["foto_base64"] = base64.b64encode(jpg).decode("ascii")
                payload["foto_mime"] = "image/jpeg"
                payload["observacion"]["origen"] = "foto"
        return payload
```

Además, en el docstring del módulo (línea 6), reemplazar

```
El snapshot anotado viaja en base64 y queda como foto de evidencia.
```

por

```
El snapshot anotado viaja en base64 y queda como foto de evidencia.
Sirve para cualquier observación de cámara (falta de casco del demo 03,
zona prohibida del demo 02) vía ``enviar_observacion``.
```

- [ ] **Step 5: Correr los tests y verificar que pasan**

```bash
cd /Users/juanpablosarobe/Documents/supervision-examples
venv/bin/python -m pytest tests/test_incident_free.py -v
```

Expected: 3 passed.

- [ ] **Step 6: Commit**

```bash
cd /Users/juanpablosarobe/Documents/supervision-examples
git add comun/incident_free.py tests/test_incident_free.py requirements.txt
git commit -m "Generalizar ClienteIncidentFree con enviar_observacion()"
```

---

### Task 2: Integrar incident-free en el demo 02 (flags, loop, config y README)

**Files:**
- Modify: `examples/02_zona_prohibida/main.py` (docstring, `parsear_args`, `main`)
- Create: `examples/02_zona_prohibida/camara.example.json`
- Modify: `examples/02_zona_prohibida/README.md` (sección nueva al final)
- Test: corrida headless manual (este demo no tiene tests unitarios; la validación es la corrida + inspección de `salida/eventos.jsonl`)

**Interfaces:**
- Consumes: `ClienteIncidentFree(ruta_config)` y `enviar_observacion(descripcion, *, categoria, subitem, num_personas, snapshot, duracion_seg, fuente)` de Task 1; `registro.segundos_abierto(clave, t_seg)`, `registro.estado_abierto(clave)`, `registro.puntual(...)` de `comun/eventos.py` (existentes).
- Produces: flags `--incident-free`, `--alerta-seg` (default 5.0), `--config-camara` (default `camara.json`) en el demo 02; evento local `puntual` con `datos={"integracion": "incident-free"}`.

- [ ] **Step 1: Agregar los flags en `parsear_args`**

En `examples/02_zona_prohibida/main.py`, después del argumento `--confirmar-frames` (línea 48–50) y antes de `--modelo`, insertar:

```python
    parser.add_argument("--incident-free", action="store_true",
                        help="envía la observación al dashboard incident-free "
                             "cuando la permanencia en zona se sostiene")
    parser.add_argument("--alerta-seg", type=float, default=5.0,
                        help="segundos sostenidos en zona para enviar la "
                             "observación a incident-free (default: 5)")
    parser.add_argument("--config-camara", default="camara.json",
                        help="config de la integración (lugar, obra, URL); "
                             "sin el archivo se usan datos simulados")
```

En el docstring del módulo, dentro de "Uso típico:" (línea 9–11), agregar una línea al final del bloque:

```
    python main.py --incident-free          # observación al dashboard a los 5 s
```

- [ ] **Step 2: Instanciar el cliente y el set de alertas en `main()`**

Después de la línea `print(f"Fuente: ...")` (línea 108), insertar:

```python
    cliente_if = None
    if args.incident_free:
        from comun.incident_free import ClienteIncidentFree
        cliente_if = ClienteIncidentFree(args.config_camara)
```

Y en la línea `frames_dentro, frames_fuera = {}, {}` (línea 122), agregar a continuación:

```python
    alertas_enviadas = set()  # claves ya reportadas a incident-free
```

- [ ] **Step 3: Agregar el bloque de envío en el loop**

En el loop de `main()`, después del bloque del banner (`if adentro_confirmados: dibujar_banner(...)`, línea ~182–184) y antes de `ahora = time.time()`, insertar:

```python
            if cliente_if:
                # estados cerrados: el mismo track puede reincidir y volver
                # a generar una observación nueva
                alertas_enviadas = {c for c in alertas_enviadas
                                    if registro.estado_abierto(c)}
                for tid in tids_frame:
                    clave = (args.nombre_zona, tid)
                    abierto = registro.segundos_abierto(clave, t_seg)
                    if (abierto is not None and abierto >= args.alerta_seg
                            and clave not in alertas_enviadas):
                        alertas_enviadas.add(clave)
                        cliente_if.enviar_observacion(
                            f"Cámara: persona (track {tid}) en zona "
                            f"prohibida '{args.nombre_zona}'",
                            categoria=2, subitem="c",
                            num_personas=1, snapshot=frame,
                            duracion_seg=abierto,
                            fuente="supervision-examples/02_zona_prohibida",
                        )
                        registro.puntual(
                            f"Observación enviada a incident-free "
                            f"(track {tid}, {abierto:.0f} s en zona)",
                            categoria_poss="2c", tipo_acto="acto_inseguro",
                            tracker_id=tid, t_seg=t_seg, frame_idx=frame_idx,
                            datos={"integracion": "incident-free"},
                        )
```

Nota: el bloque va **después** de anotar cajas/zona/banner para que el
snapshot de evidencia salga con todo dibujado (mismo orden que el demo 03).

- [ ] **Step 4: Crear `camara.example.json`**

Crear `examples/02_zona_prohibida/camara.example.json`:

```json
{
  "api_url": "http://localhost:3000/api/bot/persist",
  "camara_id": "cam-zona-01",
  "secreto": "cambiar-por-un-secreto-largo",
  "lugar": "Radio de giro retroexcavadora — Pileta API",
  "servicio_obra": "Perforación Pozo A",
  "personal": "propio",
  "severidad": 3,
  "timeout_seg": 5
}
```

- [ ] **Step 5: Validación headless sin dashboard**

```bash
cd /Users/juanpablosarobe/Documents/supervision-examples/examples/02_zona_prohibida
../../venv/bin/python main.py --source demo --zona-default --sin-ventana \
    --max-frames 300 --incident-free --alerta-seg 2
```

Expected en consola:
- `[incident-free] sin camara.json: usando datos simulados de demo`
- al menos un `[incident-free] ✗ no se pudo enviar (¿dashboard corriendo en http://localhost:3000/api/bot/persist?)` — el demo NO se corta
- el resumen final incluye `('puntual', '2c'): N` con N ≥ 1

Si no aparece ninguna observación (nadie quedó ≥ 2 s en la zona en esos
cuadros), repetir con `--alerta-seg 1 --max-frames 600`.

Verificar el registro local:

```bash
grep '"integracion": "incident-free"' salida/eventos.jsonl | tail -3
```

Expected: líneas JSON con `"descripcion": "Observación enviada a incident-free (track N, X s en zona)"`, `"categoria_poss": "2c"`.

- [ ] **Step 6: Regresión rápida de los tests de Task 1**

```bash
cd /Users/juanpablosarobe/Documents/supervision-examples
venv/bin/python -m pytest tests/test_incident_free.py -v
```

Expected: 3 passed.

- [ ] **Step 7: Agregar la sección al README del demo 02**

Al final de `examples/02_zona_prohibida/README.md`, agregar:

````markdown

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
````

- [ ] **Step 8: Commit**

```bash
cd /Users/juanpablosarobe/Documents/supervision-examples
git add examples/02_zona_prohibida/main.py \
        examples/02_zona_prohibida/camara.example.json \
        examples/02_zona_prohibida/README.md
git commit -m "Demo 02: observación a incident-free tras 5 s en zona prohibida"
```

---

## Validación opcional con el dashboard corriendo

Si el dashboard de incident-free está levantado (`docker compose up -d` en
ese repo), repetir el Step 5 de Task 2 y verificar en consola
`[incident-free] ✓ observación registrada: OBS-XXXX (foto: ...)` y en el
dashboard la observación categoría 2c con la foto de evidencia. No bloquea
el cierre del plan: es la verificación de punta a punta.
