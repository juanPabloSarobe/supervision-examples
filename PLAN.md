# Plan: Ejemplos de Supervision — Demo 1: Conteo de vehículos en tiempo real + Guía

## Contexto

Este repositorio explora la librería [Supervision de Roboflow](https://supervision.roboflow.com/) para aplicaciones reales de visión por computadora: seguridad e HSE, conteo de vehículos, control de acceso vehicular, detección de EPP y lectura de patentes.

Supervision **no es el modelo de visión, es la caja de herramientas alrededor del modelo**: el modelo de detección lo aporta YOLO, RF-DETR, Roboflow Inference u otro. Supervision aporta el formato común de detecciones (`sv.Detections`), tracking (ByteTrack), zonas poligonales (`PolygonZone`), líneas de conteo (`LineZone`), anotadores y utilidades de video.

Se acordó arrancar con:

1. **Demo ejecutable de conteo de vehículos en tiempo real**, con webcam como modo principal, y video de muestra / cámara IP RTSP como alternativas con el mismo código.
2. **Guía en español** que documente capacidades de la librería, el mapeo a los casos de uso relevados, y hardware/cámaras.

Los demás casos (persona cerca de maquinaria, EPP, patentes+OCR) quedan como roadmap para etapas siguientes.

## Casos de uso relevados y viabilidad

| Caso | ¿Se puede? | Cómo |
|---|---|---|
| Maquinaria pesada presente/ausente | ✅ Sí | Modelo de maquinaria de construcción (Roboflow Universe) o vocabulario abierto (YOLO-World) |
| Máquina trabajando vs. detenida | ⚠️ Aproximado | Se infiere con tracking (cambios de posición/geometría entre cuadros) |
| Transeúnte cerca de la máquina | ✅ Sí | Detección de personas + `PolygonZone` de riesgo → alerta |
| Conteo de vehículos | ✅ Sí | `LineZone` + tracker (este demo) |
| Registro de entrada/salida con hora | ✅ Sí | Evento de cruce de `LineZone` + tracker ID + log CSV con timestamp |
| Lectura de patentes | ⚠️ Combinado | Detector de patentes + OCR externo (PaddleOCR/EasyOCR); Supervision hace el recorte y el pipeline |
| Reconocimiento facial (identidad) | ❌ Fuera de alcance | Requiere librerías específicas y tiene implicancias de privacidad; Supervision sí puede difuminar caras |
| EPP puesto o no (casco, chaleco) | ✅ Sí | Modelos de PPE preentrenados + regla de alerta |
| Patrones de riesgo | ✅ Como composición | Reglas sobre los datos que entregan zonas, líneas y tracking |

## Estructura a crear

```
supervision-examples/
├── README.md                      # Guía principal en español (reescribir el actual)
├── PLAN.md                        # Este documento
├── requirements.txt               # supervision[assets], ultralytics, opencv-python
├── .gitignore                     # modelos .pt, videos descargados, salidas, venv
└── examples/
    └── 01_conteo_vehiculos/
        ├── README.md              # Qué hace, cómo correrlo, cómo adaptarlo a RTSP
        └── main.py                # Script del demo
```

## Contenido

### README.md principal (español)
- Qué es Supervision y qué NO es.
- Tabla de casos de uso → viabilidad → herramientas (la de arriba).
- Sección hardware: webcam USB / cámara IP con RTSP / video grabado; requisitos de cómputo (CPU vs GPU vs Jetson); cómo apuntar el mismo código a `rtsp://...`.
- Roadmap de próximos demos (02 zona de seguridad con maquinaria, 03 EPP, 04 patentes+OCR).

### examples/01_conteo_vehiculos/main.py — tiempo real con webcam como modo principal
- Modelo: **YOLOv8n** (ultralytics, ~6 MB, corre en CPU en tiempo real a resolución moderada) filtrando clases COCO de vehículos (car, motorcycle, bus, truck) — configurable con `--clases` (por ejemplo, para contar personas).
- Fuente de entrada unificada vía `--source` (mismo pipeline para las tres):
  - `--source 0` (default): **webcam en vivo** vía `cv2.VideoCapture(0)`, con ventana en tiempo real, FPS en pantalla y tecla `q` para salir.
  - `--source rtsp://...`: cámara IP.
  - `--source video.mp4` o `--source demo`: archivo o video de muestra de `supervision[assets]` — fallback para quien no tiene cámara y para verificación headless.
- Pipeline: detección → ByteTrack (en 0.28 `sv.ByteTrack` está deprecado a favor del paquete `trackers`; usar `trackers.ByteTrackTracker` si está disponible, con fallback) → `sv.LineZone` (línea configurable, default horizontal al medio del cuadro) → anotadores (cajas, etiquetas con tracker_id, trazas, contador de línea).
- Salidas:
  - Ventana en vivo anotada (modo webcam/RTSP); grabación opcional con `--grabar` → `salida/video_anotado.mp4`.
  - `salida/registro.csv`: una fila por cruce con timestamp real (`datetime.now()` en vivo; tiempo de video en archivos), tracker_id, clase y dirección (entrada/salida) — el caso "registro de qué vehículo salió y a qué hora".
  - Resumen por consola al salir (totales por dirección y por clase).
- Código comentado en español, pensado como material de aprendizaje.

### requirements.txt
`supervision[assets]>=0.28.0`, `ultralytics`, `opencv-python` (`trackers` opcional).

## Verificación

El entorno de desarrollo remoto no tiene webcam ni display, así que el camino webcam se verifica indirectamente:

1. `pip install -r requirements.txt`.
2. Correr `python examples/01_conteo_vehiculos/main.py --source demo --grabar --max-frames N --sin-ventana` (CPU): mismo pipeline que el modo webcam, sobre el video de muestra; debe generar video anotado + CSV. El flag `--sin-ventana` (headless) también sirve para correr en servidores.
3. Revisar que el CSV tenga cruces con dirección y timestamp coherentes y que los contadores in/out sean > 0.
4. Extraer un cuadro del video anotado y verificar visualmente cajas/línea/contador.
5. El modo webcam en vivo se prueba en una máquina local (`python main.py` a secas); el README del ejemplo documenta ese flujo y los problemas típicos (permisos de cámara, índice de dispositivo).
