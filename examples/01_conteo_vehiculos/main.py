"""Demo 01 — Conteo y registro vehicular (categoría 7 POSS016-F1).

Una línea virtual sobre la imagen cuenta los cruces en cada dirección y cada
cruce queda registrado con hora, tracker_id, clase y dirección: el caso
"saber qué vehículo salió del yacimiento y a qué hora".

Uso típico:
    python main.py                        # webcam en vivo (q para salir)
    python main.py --source demo          # video de muestra de tráfico
    python main.py --source rtsp://...    # cámara IP
    python main.py --clases person        # contar personas en vez de vehículos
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
                           crear_sink, crear_tracker, dibujar_fps,
                           iterar_frames)

CLASES_VEHICULO = ["car", "motorcycle", "bus", "truck"]


def parsear_args():
    parser = argparse.ArgumentParser(description=__doc__)
    agregar_argumentos_comunes(parser)
    parser.add_argument("--clases", nargs="+", default=CLASES_VEHICULO,
                        help=f"clases COCO a contar (default: {' '.join(CLASES_VEHICULO)})")
    parser.add_argument("--linea", default="0.02,0.5,0.98,0.5",
                        help="línea de conteo x1,y1,x2,y2 en coordenadas 0-1 "
                             "(default: horizontal al medio)")
    parser.add_argument("--modelo", default="yolov8n.pt",
                        help="pesos YOLO (default: yolov8n.pt, se descarga solo)")
    return parser.parse_args()


def main():
    args = parsear_args()
    modelo = YOLO(args.modelo)
    ids_clases = [k for k, v in modelo.names.items() if v in args.clases]
    if not ids_clases:
        raise SystemExit(f"Ninguna de las clases {args.clases} existe en el modelo.")

    cap, info = abrir_fuente(args.source)
    print(f"Fuente: {info.descripcion} ({info.ancho}x{info.alto} @ {info.fps:.0f} FPS)")

    x1, y1, x2, y2 = (float(v) for v in args.linea.split(","))
    linea = sv.LineZone(
        start=sv.Point(int(x1 * info.ancho), int(y1 * info.alto)),
        end=sv.Point(int(x2 * info.ancho), int(y2 * info.alto)),
        # un vehículo "cruza" cuando lo hace su punto de apoyo, no el techo
        triggering_anchors=[sv.Position.BOTTOM_CENTER],
    )

    seguir = crear_tracker()
    anot_caja = sv.BoxAnnotator(thickness=2)
    anot_etiqueta = sv.LabelAnnotator(text_scale=0.5)
    anot_traza = sv.TraceAnnotator(thickness=2)
    anot_linea = sv.LineZoneAnnotator(
        thickness=2, text_scale=0.7,
        custom_in_text="ENTRAN", custom_out_text="SALEN",
    )

    registro = RegistroEventos(demo="01_conteo_vehiculos")
    por_clase = {}
    sink = crear_sink(info) if args.grabar else None
    t_proc = time.time()
    fps_medido = 0.0

    try:
        if sink:
            sink.__enter__()
        for frame_idx, t_seg, frame in iterar_frames(cap, info, args.max_frames):
            resultado = modelo(frame, conf=args.conf, classes=ids_clases,
                               verbose=False)[0]
            detecciones = seguir(sv.Detections.from_ultralytics(resultado))

            cruzan_in, cruzan_out = linea.trigger(detecciones)
            # con 0 detecciones, data no trae class_name
            nombres = detecciones.data.get(
                "class_name", detecciones.class_id.astype(str))

            # Cada cruce es un evento operativo neutro: categoria_poss=None
            # (las categorías POSS se reservan para observaciones de seguridad)
            for direccion, mascara in (("entrada", cruzan_in), ("salida", cruzan_out)):
                for tid, clase in zip(detecciones.tracker_id[mascara],
                                      nombres[mascara]):
                    registro.puntual(
                        f"{clase} (track {tid}) cruzó la línea: {direccion}",
                        tracker_id=tid, t_seg=t_seg, frame_idx=frame_idx,
                        datos={"clase": str(clase), "direccion": direccion},
                    )
                    por_clase[(str(clase), direccion)] = \
                        por_clase.get((str(clase), direccion), 0) + 1

            etiquetas = [f"#{tid} {clase}" for tid, clase in
                         zip(detecciones.tracker_id, nombres)]
            frame = anot_traza.annotate(frame, detecciones)
            frame = anot_caja.annotate(frame, detecciones)
            frame = anot_etiqueta.annotate(frame, detecciones, labels=etiquetas)
            anot_linea.annotate(frame, line_counter=linea)

            ahora = time.time()
            fps_medido = 0.9 * fps_medido + 0.1 * (1.0 / max(ahora - t_proc, 1e-6))
            t_proc = ahora
            dibujar_fps(frame, fps_medido)

            if sink:
                sink.write_frame(frame)
            if not args.sin_ventana:
                cv2.imshow("Demo 01 - Conteo vehicular (q para salir)", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    finally:
        if sink:
            sink.__exit__(None, None, None)
        cap.release()
        cv2.destroyAllWindows()
        registro.cerrar()

    print(f"\nTotales: entran={linea.in_count}  salen={linea.out_count}")
    for (clase, direccion), n in sorted(por_clase.items()):
        print(f"  {clase:12s} {direccion}: {n}")
    print(f"Registro: {registro.dir_salida / 'registro.csv'} y eventos.jsonl")


if __name__ == "__main__":
    main()
