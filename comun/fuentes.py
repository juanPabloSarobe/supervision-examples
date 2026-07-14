"""Apertura unificada de fuentes de video y utilidades compartidas.

La convención de ``--source`` es la misma en todos los demos:

- ``0`` (o cualquier número): webcam por índice — ``0`` suele ser la
  integrada, ``1`` la USB.
- ``rtsp://usuario:clave@ip:554/...``: cámara IP / NVR (probar antes en VLC:
  si VLC la muestra, esto funciona con la misma URL).
- ``ruta/a/video.mp4``: archivo de video.
- ``demo``: descarga y usa un video de muestra de ``supervision[assets]``.
"""

import argparse
import time
from dataclasses import dataclass

import cv2
import numpy as np
import supervision as sv


@dataclass
class InfoFuente:
    descripcion: str
    es_vivo: bool          # webcam/RTSP: True — archivo: False
    fps: float
    ancho: int
    alto: int

    @property
    def resolucion(self):
        return (self.ancho, self.alto)


def abrir_fuente(source: str, asset_demo=None):
    """Abre la fuente y devuelve (cv2.VideoCapture, InfoFuente)."""
    es_vivo = False
    if source == "demo":
        from supervision.assets import VideoAssets, download_assets
        asset = asset_demo or VideoAssets.VEHICLES
        ruta = download_assets(asset)
        cap = cv2.VideoCapture(ruta)
        descripcion = f"video de muestra {ruta}"
    elif source.isdigit():
        cap = cv2.VideoCapture(int(source))
        es_vivo = True
        descripcion = f"webcam {source}"
    elif "://" in source:
        cap = cv2.VideoCapture(source)
        es_vivo = True
        descripcion = "stream " + source.split("@")[-1]  # sin credenciales
    else:
        cap = cv2.VideoCapture(source)
        descripcion = f"archivo {source}"

    if not cap.isOpened():
        raise RuntimeError(
            f"No pude abrir la fuente {descripcion!r}. Si es webcam, revisá el "
            "índice de dispositivo y los permisos de cámara del sistema; si es "
            "RTSP, probá la URL en VLC primero."
        )

    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps != fps or fps > 120:  # 0, NaN o valores absurdos
        fps = 30.0
    info = InfoFuente(
        descripcion=descripcion,
        es_vivo=es_vivo,
        fps=float(fps),
        ancho=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 640,
        alto=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 480,
    )
    return cap, info


def iterar_frames(cap, info: InfoFuente, max_frames=None):
    """Genera ``(frame_idx, t_seg, frame)``.

    ``t_seg`` es la línea de tiempo del evento: reloj de pared en fuentes en
    vivo, tiempo de video en archivos (así la verificación headless es
    determinística).
    """
    t0 = time.time()
    frame_idx = 0
    while True:
        if max_frames is not None and frame_idx >= max_frames:
            break
        ok, frame = cap.read()
        if not ok:
            break
        t_seg = (time.time() - t0) if info.es_vivo else (frame_idx / info.fps)
        yield frame_idx, t_seg, frame
        frame_idx += 1


def crear_tracker():
    """ByteTrack con la API nueva (paquete ``trackers``) si está instalada,
    o el ``sv.ByteTrack`` clásico (deprecado en 0.28, se elimina en 0.30).
    Devuelve una función ``detections -> detections`` con tracker_id."""
    try:
        from trackers import ByteTrackTracker  # pip install trackers
        tracker = ByteTrackTracker()
        return tracker.update
    except ImportError:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            tracker = sv.ByteTrack()
        return tracker.update_with_detections


def agregar_argumentos_comunes(parser: argparse.ArgumentParser):
    parser.add_argument("--source", default="0",
                        help="0=webcam, rtsp://..., ruta de video, o 'demo' (default: 0)")
    parser.add_argument("--grabar", action="store_true",
                        help="graba el video anotado en salida/video_anotado.mp4")
    parser.add_argument("--sin-ventana", action="store_true",
                        help="modo headless: sin ventana en vivo (servidores/CI)")
    parser.add_argument("--max-frames", type=int, default=None,
                        help="corta después de N cuadros (para pruebas)")
    parser.add_argument("--conf", type=float, default=0.3,
                        help="umbral de confianza de detección (default: 0.3)")
    return parser


def crear_sink(info: InfoFuente, ruta="salida/video_anotado.mp4"):
    video_info = sv.VideoInfo(width=info.ancho, height=info.alto, fps=int(round(info.fps)))
    return sv.VideoSink(target_path=ruta, video_info=video_info)


def dibujar_fps(frame, fps_medido):
    cv2.putText(frame, f"{fps_medido:.1f} FPS", (10, frame.shape[0] - 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(frame, f"{fps_medido:.1f} FPS", (10, frame.shape[0] - 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)


def dibujar_banner(frame, texto, color_bgr, y_offset=0):
    """Banner semitransparente (ALERTA / semáforo). `y_offset` apila varios
    banners en el mismo cuadro (usado por demos con más de una zona en
    alerta a la vez); con el default 0 se comporta igual que antes."""
    alto_banner = 44
    y0, y1 = y_offset, y_offset + alto_banner
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, y0), (frame.shape[1], y1), color_bgr, -1)
    cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, dst=frame)
    cv2.putText(frame, texto, (12, y0 + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                (255, 255, 255), 2, cv2.LINE_AA)


def normalizar_puntos(puntos_px, resolucion):
    w, h = resolucion
    return [[round(x / w, 4), round(y / h, 4)] for x, y in puntos_px]


def desnormalizar_puntos(puntos_norm, resolucion):
    w, h = resolucion
    return np.array([[int(x * w), int(y * h)] for x, y in puntos_norm], dtype=int)
