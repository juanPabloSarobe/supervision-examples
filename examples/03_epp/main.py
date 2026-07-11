"""Demo 03 — Detección de EPP: casco (POSS 3a).

Semáforo en vivo: verde si todas las personas visibles tienen casco, rojo si
alguien está sin casco. Cada incumplimiento sostenido genera un evento con
snapshot; al recuperar el casco se cierra con la duración.

La prueba casera: pararse a 2-3 metros de la webcam (medio cuerpo visible,
luz de frente) y ponerse/sacarse un casco de obra.

Uso típico:
    python main.py                        # webcam + modelo de EPP automático
    python main.py --modelo pesos.pt      # un modelo de PPE propio
    python main.py --source obra.mp4 --sin-ventana --grabar   # sobre video

Modelo de EPP: por defecto intenta descargar un detector de cascos publicado
en Hugging Face (keremberke/yolov8m-hard-hat-detection, clases Hardhat /
NO-Hardhat). La clase negativa explícita (NO-Hardhat) es más robusta que
inferir "no tiene casco" por geometría, así que se usa directamente; la
asociación geométrica (casco en el tercio superior de la caja de la persona)
queda para modelos que no traen clase negativa.
"""

import argparse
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
                           crear_sink, crear_tracker, dibujar_banner,
                           dibujar_fps, iterar_frames)

MODELO_EPP_HF = ("keremberke/yolov8m-hard-hat-detection", "best.pt")

# Nombres de clase típicos en modelos de PPE, normalizados a minúsculas
NOMBRES_SIN_CASCO = {"no-hardhat", "no_hardhat", "no-helmet", "no_helmet", "head"}
NOMBRES_CON_CASCO = {"hardhat", "helmet", "casco"}


def parsear_args():
    parser = argparse.ArgumentParser(description=__doc__)
    agregar_argumentos_comunes(parser)
    parser.add_argument("--modelo", default="auto",
                        help="pesos del modelo de EPP (.pt); 'auto' descarga "
                             "el de Hugging Face")
    parser.add_argument("--confirmar-frames", type=int, default=15,
                        help="cuadros seguidos sin casco para disparar el "
                             "evento (histéresis, default: 15 ≈ 1.5 s)")
    parser.add_argument("--incident-free", action="store_true",
                        help="envía la observación al dashboard incident-free "
                             "cuando la falta de casco se sostiene")
    parser.add_argument("--alerta-seg", type=float, default=10.0,
                        help="segundos sostenidos sin casco para enviar la "
                             "observación a incident-free (default: 10)")
    parser.add_argument("--config-camara", default="camara.json",
                        help="config de la integración (lugar, obra, URL); "
                             "sin el archivo se usan datos simulados")
    return parser.parse_args()


def cargar_modelo_epp(arg_modelo):
    if arg_modelo != "auto":
        return YOLO(arg_modelo)
    from huggingface_hub import hf_hub_download
    repo, archivo = MODELO_EPP_HF
    print(f"Descargando modelo de EPP: {repo} ...")
    ruta = hf_hub_download(repo_id=repo, filename=archivo)
    return YOLO(ruta)


def clasificar_clases(nombres):
    """Separa los ids del modelo de EPP en {con casco} y {sin casco}."""
    sin_casco = {k for k, v in nombres.items() if v.lower() in NOMBRES_SIN_CASCO}
    con_casco = {k for k, v in nombres.items() if v.lower() in NOMBRES_CON_CASCO}
    return con_casco, sin_casco


def asociar_a_persona(caja_epp, personas_xyxy):
    """Índice de la persona cuyo tercio superior contiene el centro de la
    detección de casco/cabeza, o None."""
    cx = (caja_epp[0] + caja_epp[2]) / 2
    cy = (caja_epp[1] + caja_epp[3]) / 2
    for i, (x1, y1, x2, y2) in enumerate(personas_xyxy):
        if x1 <= cx <= x2 and y1 <= cy <= y1 + (y2 - y1) / 3:
            return i
    return None


def main():
    args = parsear_args()
    modelo_personas = YOLO("yolov8n.pt")
    clase_persona = [k for k, v in modelo_personas.names.items() if v == "person"]
    modelo_epp = cargar_modelo_epp(args.modelo)
    ids_con_casco, ids_sin_casco = clasificar_clases(modelo_epp.names)
    if not ids_con_casco and not ids_sin_casco:
        raise SystemExit(
            f"El modelo de EPP no tiene clases reconocibles ({modelo_epp.names}). "
            "Esperaba nombres tipo hardhat/no-hardhat/helmet."
        )
    print(f"Clases EPP: con casco={ids_con_casco}, sin casco={ids_sin_casco}")

    from supervision.assets import VideoAssets
    cap, info = abrir_fuente(args.source, asset_demo=VideoAssets.PEOPLE_WALKING)
    print(f"Fuente: {info.descripcion} ({info.ancho}x{info.alto} @ {info.fps:.0f} FPS)")

    cliente_if = None
    if args.incident_free:
        from comun.incident_free import ClienteIncidentFree
        cliente_if = ClienteIncidentFree(args.config_camara)

    seguir = crear_tracker()
    anot_caja = sv.BoxAnnotator(thickness=2)
    anot_etiqueta = sv.LabelAnnotator(text_scale=0.5)
    registro = RegistroEventos(demo="03_epp")
    sin_casco_frames, con_casco_frames = {}, {}
    alertas_enviadas = set()  # claves ya reportadas a incident-free
    sink = crear_sink(info) if args.grabar else None
    t_proc = time.time()
    fps_medido = 0.0
    t_seg = None

    try:
        if sink:
            sink.__enter__()
        for frame_idx, t_seg, frame in iterar_frames(cap, info, args.max_frames):
            res_personas = modelo_personas(frame, conf=args.conf,
                                           classes=clase_persona, verbose=False)[0]
            personas = seguir(sv.Detections.from_ultralytics(res_personas))

            res_epp = modelo_epp(frame, conf=args.conf, verbose=False)[0]
            epp = sv.Detections.from_ultralytics(res_epp)

            # Estado por persona: ¿tiene casco asociado? ¿o cabeza sin casco?
            estado = {}  # idx persona -> True (con casco) / False (sin casco)
            for caja, clase_id in zip(epp.xyxy, epp.class_id):
                idx = asociar_a_persona(caja, personas.xyxy)
                if idx is None:
                    continue
                if int(clase_id) in ids_sin_casco:
                    estado[idx] = False
                elif int(clase_id) in ids_con_casco and idx not in estado:
                    estado[idx] = True

            etiquetas = []
            hay_violacion_confirmada = False
            tids_frame = set()
            for i, tid in enumerate(personas.tracker_id):
                tid = int(tid)
                tids_frame.add(tid)
                tiene_casco = estado.get(i)
                if tiene_casco is False:
                    con_casco_frames.pop(tid, None)
                    sin_casco_frames[tid] = sin_casco_frames.get(tid, 0) + 1
                    if sin_casco_frames[tid] == args.confirmar_frames:
                        registro.ingreso(
                            ("sin_casco", tid),
                            f"Persona (track {tid}) sin casco",
                            categoria_poss="3a", tipo_acto="acto_inseguro",
                            tracker_id=tid, t_seg=t_seg, frame_idx=frame_idx,
                            snapshot=frame,
                        )
                    etiquetas.append(f"#{tid} SIN CASCO")
                elif tiene_casco:
                    sin_casco_frames.pop(tid, None)
                    con_casco_frames[tid] = con_casco_frames.get(tid, 0) + 1
                    if con_casco_frames[tid] >= args.confirmar_frames:
                        registro.egreso(("sin_casco", tid),
                                        f"Persona (track {tid}) recuperó el casco",
                                        t_seg=t_seg, frame_idx=frame_idx)
                    etiquetas.append(f"#{tid} casco OK")
                else:
                    # sin señal de EPP este cuadro: no acumula ni resetea
                    etiquetas.append(f"#{tid}")
                if registro.estado_abierto(("sin_casco", tid)):
                    hay_violacion_confirmada = True
            # Personas que salieron del cuadro: cerrar su estado
            for tid in [t for t in list(sin_casco_frames) if t not in tids_frame]:
                sin_casco_frames.pop(tid)
                registro.egreso(("sin_casco", tid),
                                f"Persona (track {tid}) salió del cuadro",
                                t_seg=t_seg, frame_idx=frame_idx)

            frame = anot_caja.annotate(frame, personas)
            frame = anot_etiqueta.annotate(frame, personas, labels=etiquetas)

            if len(personas) == 0:
                dibujar_banner(frame, "Sin personas en cuadro", (120, 120, 120))
            elif hay_violacion_confirmada:
                dibujar_banner(frame, "ROJO: persona sin casco", (0, 0, 200))
            else:
                dibujar_banner(frame, "VERDE: EPP en regla", (0, 140, 0))

            if cliente_if:
                # estados cerrados: el mismo track puede reincidir y volver
                # a generar una observación nueva
                alertas_enviadas = {c for c in alertas_enviadas
                                    if registro.estado_abierto(c)}
                for tid in tids_frame:
                    clave = ("sin_casco", tid)
                    abierto = registro.segundos_abierto(clave, t_seg)
                    if (abierto is not None and abierto >= args.alerta_seg
                            and clave not in alertas_enviadas):
                        alertas_enviadas.add(clave)
                        cliente_if.enviar_sin_casco(
                            f"Cámara: persona sin casco (track {tid}) en "
                            "zona operativa",
                            num_personas=1, snapshot=frame,
                            duracion_seg=abierto,
                        )
                        registro.puntual(
                            f"Observación enviada a incident-free "
                            f"(track {tid}, {abierto:.0f} s sin casco)",
                            categoria_poss="3a", tipo_acto="acto_inseguro",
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
                cv2.imshow("Demo 03 - EPP casco (q para salir)", frame)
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
