# Diseño — Integración incident-free en el demo 02 (zona prohibida)

**Fecha:** 2026-07-20
**Estado:** aprobado por Juan Pablo (secciones 1 y 2)

## Objetivo

Cuando una persona permanece más de 5 segundos (configurable) dentro de una
zona prohibida en el demo `examples/02_zona_prohibida`, enviar una observación
al dashboard de incident-free_systemic_learning, con el mismo mecanismo que ya
usa el demo `03_epp` para la falta de casco: misma API (`POST /api/bot/persist`),
snapshot anotado como evidencia, envío en hilo aparte, y el demo sigue
funcionando aunque el dashboard no esté corriendo.

## Decisiones tomadas

- **Categoría POSS:** la observación llega como categoría **2, sub-ítem "c"**
  ("Posiciones de las Personas — Atrapado dentro, sobre o entre"), coherente
  con la `categoria_poss="2c"` que el demo 02 ya usa en sus eventos locales.
- **Umbral:** flag `--alerta-seg` con default **5.0 segundos**, configurable
  igual que en el demo 03 (que usa default 10).
- **Enfoque de implementación:** generalizar `ClienteIncidentFree` con un
  método `enviar_observacion()` parametrizado; `enviar_sin_casco()` queda como
  wrapper de compatibilidad que produce el payload idéntico al actual.
- **Granularidad:** una observación por persona (track) por episodio, con
  reincidencia permitida: si la persona sale de la zona y vuelve a entrar,
  puede generar una observación nueva (mismo criterio que el casco).
- **Alcance:** solo `comun/incident_free.py` y `examples/02_zona_prohibida`
  (más su README y `camara.example.json`). El demo 03 no cambia de
  comportamiento. La carpeta `04_zonas_multiples` no tiene código trackeado y
  queda fuera de alcance.

## Sección 1 — `comun/incident_free.py`

Nuevo método genérico en `ClienteIncidentFree`:

```python
def enviar_observacion(self, descripcion, *, categoria, subitem,
                       num_personas=1, snapshot=None, duracion_seg=None,
                       acciones_correctivas=None, fuente=None, en_hilo=True):
```

- Arma el payload exactamente como hoy: `reporter_hash`, `canal: "camara"`,
  `lugar` / `servicio_obra` / `personal` / `severidad` desde la config,
  `prioridad` derivada de la severidad (`PRIORIDAD_POR_SEVERIDAD`), tipo
  `"inseguro"`, fecha actual, snapshot JPEG en base64 con
  `origen: "foto"`.
- Pasan a ser parámetros lo que hoy está fijo:
  - `categoria` (int) y `subitem` (str) del payload;
  - `acciones_correctivas`, con el texto actual ("Alerta automática del
    sistema de visión; aviso al supervisor de turno") como default;
  - `fuente`, que va en `raw_llm_json` (hoy cableado a
    `"supervision-examples/03_epp"`).
- El sufijo `" — incumplimiento sostenido X s"` cuando viene `duracion_seg`
  queda dentro del método genérico.
- `enviar_sin_casco()` se conserva como wrapper: llama a
  `enviar_observacion(categoria=3, subitem="a",
  fuente="supervision-examples/03_epp")`. El payload resultante es idéntico
  al que produce el código actual.

## Sección 2 — `examples/02_zona_prohibida/main.py`

**Flags nuevos** (espejo del demo 03):

| Flag | Default | Descripción |
|---|---|---|
| `--incident-free` | off | activa el envío al dashboard |
| `--alerta-seg` | `5.0` | segundos sostenidos en zona para disparar la observación |
| `--config-camara` | `camara.json` | config opcional de la integración |

**Lógica en el loop** (sin tocar la detección ni la histéresis existentes):

1. El estado "persona en zona" ya se abre con `registro.ingreso()` tras la
   histéresis de `--confirmar-frames` (5 cuadros) y
   `registro.segundos_abierto(clave, t_seg)` mide cuánto lleva abierto.
2. Después de anotar el frame (cajas, etiquetas y polígono de zona dibujados,
   para que la evidencia sea clara), un bloque idéntico en estructura al del
   demo 03:
   - purgar de `alertas_enviadas` las claves cuyo estado ya cerró
     (habilita la reincidencia);
   - por cada track con estado abierto ≥ `alerta_seg` y aún no reportado:
     `cliente_if.enviar_observacion(...)` con `categoria=2, subitem="c"`,
     `fuente="supervision-examples/02_zona_prohibida"`, el frame anotado como
     snapshot y la duración; más un `registro.puntual(...)` local con
     `categoria_poss="2c"` y `datos={"integracion": "incident-free"}` que
     deja constancia del envío en `eventos.jsonl`.
3. Descripción de la observación:
   `"Cámara: persona (track N) en zona prohibida '<nombre-zona>'"` (usa
   `--nombre-zona`).

**Nota de comportamiento:** el reloj arranca cuando el ingreso se *confirma*
(después de la histéresis, ≈0.5 s a 10 FPS), no cuando la persona pisa la
zona. Con el default de 5 s la observación sale ~5.5 s después de la entrada
física. Es el mismo criterio del demo 03 y evita falsos positivos de gente
que roza el borde.

**Config y documentación:**

- `examples/02_zona_prohibida/camara.example.json` nuevo, adaptado
  (`camara_id: "cam-zona-01"`, lugar acorde a una zona de riesgo).
- Sección nueva en `examples/02_zona_prohibida/README.md`:
  "Integración con incident-free (`--incident-free`)", espejo de la del 03,
  con comandos de ejemplo y la explicación del umbral de 5 s.

## Manejo de errores

Idéntico al actual del cliente: si el dashboard no está corriendo, el POST
falla, se loguea el error por consola y el demo sigue; el evento igual queda
en el registro local (jsonl/CSV). El POST corre en un hilo daemon para no
congelar el video en vivo. Timeout configurable (`timeout_seg`).

## Validación

1. Sin dashboard:
   `python main.py --source demo --zona-default --sin-ventana --max-frames 300 --incident-free --alerta-seg 2`
   → debe loguear el error de conexión y terminar normalmente; en
   `salida/eventos.jsonl` debe aparecer el evento puntual
   "Observación enviada a incident-free…".
2. Con dashboard corriendo (`docker compose up -d` en incident-free): misma
   corrida → la observación llega con folio OBS-XXXX, categoría 2c, prioridad
   según severidad de la config y el snapshot como foto de evidencia.
3. Regresión del demo 03: correr una pasada corta con `--incident-free` (o
   inspección del payload) para confirmar que el wrapper produce la misma
   observación que antes.

## Fuera de alcance

- Cambios de comportamiento en el demo 03.
- La carpeta `04_zonas_multiples` (sin código trackeado).
- Soporte multi-zona o categorías configurables por zona (se puede sumar
  después usando el mismo `enviar_observacion()`).
