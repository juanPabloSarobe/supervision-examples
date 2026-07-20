"""Demo 02 — Zona prohibida / proximidad persona-maquinaria (POSS 2b/2c).

Se dibuja un polígono de riesgo sobre la imagen (el radio de giro de una
retroexcavadora, una zona de carga suspendida). Cuando una persona entra,
salta la alerta en pantalla y queda el evento con snapshot; al salir se
registra cuánto tiempo estuvo expuesta.

Uso típico:
    python main.py                          # webcam: dibujás la zona con el mouse
    python main.py --zona zona.json         # reutiliza una zona ya dibujada
    python main.py --source demo --zona-default --sin-ventana   # headless
    python main.py --incident-free          # observación al dashboard a los 5 s

Dibujo de zona: click izquierdo agrega vértices, Enter confirma (mínimo 3),
'r' rehace. La zona se guarda en zona.json en coordenadas normalizadas 0-1,
así sobrevive un cambio de webcam o de resolución.
"""

import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import supervision as sv
from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from comun import RegistroEventos
from comun.fuentes import (abrir_fuente, agregar_argumentos_comunes,
                           crear_sink, crear_tracker, desnormalizar_puntos,
                           dibujar_banner, dibujar_fps, iterar_frames,
                           normalizar_puntos)

ZONA_DEFAULT_NORM = [[0.3, 0.3], [0.7, 0.3], [0.7, 0.9], [0.3, 0.9]]


def parsear_args():
    parser = argparse.ArgumentParser(description=__doc__)
    agregar_argumentos_comunes(parser)
    parser.add_argument("--zona", default=None,
                        help="archivo zona.json con un polígono ya dibujado")
    parser.add_argument("--zona-default", action="store_true",
                        help="usa un rectángulo central (modo headless)")
    parser.add_argument("--nombre-zona", default="zona_riesgo",
                        help="nombre de la zona en los eventos")
    parser.add_argument("--confirmar-frames", type=int, default=5,
                        help="cuadros seguidos para confirmar ingreso/egreso "
                             "(histéresis, default: 5)")
    parser.add_argument("--incident-free", action="store_true",
                        help="envía la observación al dashboard incident-free "
                             "cuando la permanencia en zona se sostiene")
    parser.add_argument("--alerta-seg", type=float, default=5.0,
                        help="segundos sostenidos en zona para enviar la "
                             "observación a incident-free (default: 5)")
    parser.add_argument("--config-camara", default="camara.json",
                        help="config de la integración (lugar, obra, URL); "
                             "sin el archivo se usan datos simulados")
    parser.add_argument("--modelo", default="yolov8n.pt")
    return parser.parse_args()


def dibujar_zona_interactiva(frame):
    """Congela el primer cuadro y deja dibujar el polígono con el mouse."""
    puntos = []

    def click(evento, x, y, _flags, _param):
        if evento == cv2.EVENT_LBUTTONDOWN:
            puntos.append((x, y))

    ventana = "Dibuja la zona (click=vertice, Enter=confirmar, r=rehacer)"
    cv2.namedWindow(ventana)
    cv2.setMouseCallback(ventana, click)
    while True:
        vista = frame.copy()
        if len(puntos) > 1:
            cv2.polylines(vista, [np.array(puntos)], False, (0, 0, 255), 2)
        for p in puntos:
            cv2.circle(vista, p, 5, (0, 0, 255), -1)
        cv2.imshow(ventana, vista)
        tecla = cv2.waitKey(30) & 0xFF
        if tecla == ord("r"):
            puntos.clear()
        elif tecla in (13, 10) and len(puntos) >= 3:  # Enter
            break
    cv2.destroyWindow(ventana)
    return puntos


def obtener_poligono(args, cap, info):
    if args.zona:
        datos = json.loads(Path(args.zona).read_text())
        return desnormalizar_puntos(datos["puntos_norm"], info.resolucion)
    if args.zona_default or args.sin_ventana:
        return desnormalizar_puntos(ZONA_DEFAULT_NORM, info.resolucion)

    ok, primer_frame = cap.read()
    if not ok:
        raise RuntimeError("No pude leer un cuadro para dibujar la zona.")
    puntos = dibujar_zona_interactiva(primer_frame)
    Path("zona.json").write_text(json.dumps({
        "puntos_norm": normalizar_puntos(puntos, info.resolucion),
        "resolucion_origen": list(info.resolucion),
    }, indent=2))
    print("Zona guardada en zona.json — reutilizala con --zona zona.json")
    return np.array(puntos, dtype=int)


def main():
    args = parsear_args()
    modelo = YOLO(args.modelo)
    clase_persona = [k for k, v in modelo.names.items() if v == "person"]

    from supervision.assets import VideoAssets
    cap, info = abrir_fuente(args.source, asset_demo=VideoAssets.PEOPLE_WALKING)
    print(f"Fuente: {info.descripcion} ({info.ancho}x{info.alto} @ {info.fps:.0f} FPS)")

    cliente_if = None
    if args.incident_free:
        from comun.incident_free import ClienteIncidentFree
        cliente_if = ClienteIncidentFree(args.config_camara)

    poligono = obtener_poligono(args, cap, info)
    zona = sv.PolygonZone(polygon=poligono,
                          triggering_anchors=[sv.Position.BOTTOM_CENTER])
    anot_zona = sv.PolygonZoneAnnotator(zone=zona, color=sv.Color.RED,
                                        thickness=2, text_scale=0.7)
    seguir = crear_tracker()
    anot_caja = sv.BoxAnnotator(thickness=2)
    anot_etiqueta = sv.LabelAnnotator(text_scale=0.5)

    registro = RegistroEventos(demo="02_zona_prohibida")
    # Histéresis por track: evita que un parpadeo de detección al borde de la
    # zona genere ráfagas de ingresos/egresos falsos.
    frames_dentro, frames_fuera = {}, {}
    alertas_enviadas = set()  # claves ya reportadas a incident-free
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
            en_zona = zona.trigger(detecciones)

            tids_frame = set()
            for tid, dentro in zip(detecciones.tracker_id, en_zona):
                tid = int(tid)
                tids_frame.add(tid)
                clave = (args.nombre_zona, tid)
                if dentro:
                    frames_fuera.pop(tid, None)
                    frames_dentro[tid] = frames_dentro.get(tid, 0) + 1
                    if frames_dentro[tid] == args.confirmar_frames:
                        registro.ingreso(
                            clave,
                            f"Persona (track {tid}) ingresó a la zona de "
                            f"riesgo '{args.nombre_zona}'",
                            categoria_poss="2c", tipo_acto="acto_inseguro",
                            tracker_id=tid, t_seg=t_seg, frame_idx=frame_idx,
                            datos={"zona": args.nombre_zona},
                            snapshot=frame,
                        )
                else:
                    frames_dentro.pop(tid, None)
                    frames_fuera[tid] = frames_fuera.get(tid, 0) + 1
                    if frames_fuera[tid] >= args.confirmar_frames:
                        registro.egreso(
                            clave,
                            f"Persona (track {tid}) salió de la zona "
                            f"'{args.nombre_zona}'",
                            t_seg=t_seg, frame_idx=frame_idx,
                            datos={"zona": args.nombre_zona},
                        )
            # Tracks que desaparecieron del cuadro cuentan como egreso
            for tid in [t for t in frames_dentro if t not in tids_frame]:
                frames_dentro.pop(tid)
                registro.egreso((args.nombre_zona, tid),
                                f"Persona (track {tid}) salió del cuadro",
                                t_seg=t_seg, frame_idx=frame_idx,
                                datos={"zona": args.nombre_zona})

            etiquetas = [f"#{tid}" for tid in detecciones.tracker_id]
            frame = anot_caja.annotate(frame, detecciones)
            frame = anot_etiqueta.annotate(frame, detecciones, labels=etiquetas)
            frame = anot_zona.annotate(frame)

            adentro_confirmados = sum(
                1 for c in list(frames_dentro.values()) if c >= args.confirmar_frames
            )
            if adentro_confirmados:
                dibujar_banner(frame, f"ALERTA: {adentro_confirmados} persona(s) "
                                      "en zona de riesgo", (0, 0, 200))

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

            ahora = time.time()
            fps_medido = 0.9 * fps_medido + 0.1 * (1.0 / max(ahora - t_proc, 1e-6))
            t_proc = ahora
            dibujar_fps(frame, fps_medido)

            if sink:
                sink.write_frame(frame)
            if not args.sin_ventana:
                cv2.imshow("Demo 02 - Zona prohibida (q para salir)", frame)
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
