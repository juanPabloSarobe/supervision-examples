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
