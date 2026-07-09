# Demo 01 — Conteo y registro vehicular

Una línea virtual cuenta cruces en ambas direcciones y cada cruce queda
registrado con hora, ID de seguimiento, clase y dirección. Es la base del caso
real "qué vehículo salió del yacimiento y a qué hora".

## Correr

```bash
# Webcam en vivo (apuntala a la calle o al estacionamiento; q para salir)
python main.py

# Sin cámara: video de muestra de tráfico (se descarga solo)
python main.py --source demo

# Cámara IP (probá la URL antes en VLC)
python main.py --source "rtsp://usuario:clave@192.168.1.108:554/Streaming/Channels/102"

# Contar personas en vez de vehículos
python main.py --clases person

# Headless (servidor / verificación), grabando el video anotado
python main.py --source demo --sin-ventana --grabar --max-frames 300
```

## Ajustes

- `--linea x1,y1,x2,y2`: posición de la línea en coordenadas 0–1.
  Default `0.02,0.5,0.98,0.5` (horizontal al medio). Para una tranquera
  vertical: `0.5,0.05,0.5,0.95`.
- El cruce se dispara con el **punto de apoyo** del vehículo
  (`BOTTOM_CENTER`), no con el techo — cruzar "por arriba" no cuenta.
- `--modelo yolov8s.pt` para más precisión si hay GPU.

## Salidas

- `salida/registro.csv` y `salida/eventos.jsonl`: una fila/línea por cruce con
  timestamp, tracker_id, clase y dirección. Los cruces son eventos operativos
  neutros (`categoria_poss: null`).
- `salida/video_anotado.mp4` con `--grabar`.
- Resumen por consola al salir (totales por dirección y por clase).

## Problemas típicos

- **Ventana negra en Mac**: dar permiso de cámara a Terminal
  (Configuración → Privacidad y seguridad → Cámara).
- **Webcam equivocada**: la integrada suele ser `--source 0`, la USB `1`.
- **RTSP no conecta**: probar la misma URL en VLC. Si VLC tampoco puede, es
  red/credenciales/URL, no este script.
