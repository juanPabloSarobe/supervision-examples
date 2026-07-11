# Demo 03 — Detección de EPP: casco

Semáforo en vivo: **verde** si todas las personas visibles tienen casco,
**rojo** si alguien está sin casco. El incumplimiento sostenido genera un
evento POSS **3a** (EPP — Cabeza) con snapshot; al recuperar el casco se
cierra con la duración.

## La prueba casera (la del casco del baúl)

```bash
python main.py
```

1. La primera corrida descarga el modelo de EPP (~50 MB) y el YOLOv8n de
   personas (~6 MB). Después funciona offline.
2. Parate a **2–3 metros** de la webcam, que se te vea al menos medio cuerpo,
   con luz de frente (no a contraluz de una ventana). Los modelos de EPP
   están entrenados con gente en obra a distancia media: en primerísimo
   plano fallan más.
3. Sin casco → a ~1.5 s (histéresis de 15 cuadros) la caja pasa a "SIN
   CASCO", el semáforo a rojo, y queda el evento con snapshot en
   `salida/eventos/`.
4. Con el casco puesto → vuelve a verde y el evento se cierra con la
   duración del incumplimiento.
5. `q` para salir; el resumen queda en consola y todo el historial en
   `salida/eventos.jsonl`.

**Antes de la presentación en el polo: ensayar SIEMPRE con el casco real y la
iluminación real del lugar.** Si el modelo no acompaña ese día, plan B: correr
sobre un video de obra (`--source video_obra.mp4`).

## Modelo de EPP

- Por defecto (`--modelo auto`) descarga
  [`keremberke/yolov8m-hard-hat-detection`](https://huggingface.co/keremberke/yolov8m-hard-hat-detection)
  de Hugging Face (licencia AGPL-3.0, clases `Hardhat` / `NO-Hardhat`).
- La clase negativa explícita (`NO-Hardhat`) se usa directamente — es más
  robusta que inferir la falta de casco por geometría. La asociación
  geométrica (casco en el tercio superior de la caja de la persona) queda
  como criterio para modelos sin clase negativa.
- `--modelo ruta/pesos.pt` acepta cualquier detector YOLO de PPE: hay muchos
  en [Roboflow Universe](https://universe.roboflow.com/search?q=ppe+helmet)
  (algunos con clase `vest` para extender a chaleco → categoría 3h).

## Integración con incident-free (`--incident-free`)

Si la falta de casco se sostiene (default: **10 s**, configurable con
`--alerta-seg`), el demo envía la observación al dashboard de
[incident-free_systemic_learning](https://github.com/juanPabloSarobe/incident-free_systemic_learning)
por la misma API que usa el bot de WhatsApp — la cámara se vuelve un
observador más, con `canal: "camara"` para distinguirla en los KPIs:

```bash
# con el dashboard corriendo (docker compose up -d en incident-free):
python main.py --incident-free                  # webcam + envío a los 10 s
python main.py --incident-free --alerta-seg 5   # umbral más corto para ensayar
```

- La observación llega con folio (OBS-XXXX), categoría **3 (EPP)** sub-ítem
  **a**, tipo `inseguro`, prioridad roja y el **snapshot anotado como foto de
  evidencia**. Una observación por persona (track) por incumplimiento.
- Los datos que la cámara no sabe (lugar, servicio/obra, severidad) salen de
  `camara.json` (copiar de [`camara.example.json`](camara.example.json));
  sin ese archivo se usan valores simulados de demo.
- Si el dashboard no está corriendo, se loguea el error por consola y el demo
  sigue: el evento igual queda en el registro local.
- El envío corre en un hilo aparte: el video en vivo no se congela.

## Cómo funciona por dentro

Corre **dos modelos por cuadro**: YOLOv8n para personas (con tracking, así el
evento sigue a la misma persona) y el modelo de EPP para cascos. Cada
detección de casco/no-casco se asocia a la persona cuyo tercio superior
contiene su centro. En CPU esto anda a ~5–8 FPS (suficiente para la prueba);
en Apple Silicon (MPS) o con GPU NVIDIA va a tiempo real cómodo.
