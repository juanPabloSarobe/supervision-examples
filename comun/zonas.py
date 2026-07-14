"""Zonas (geocercas) múltiples: definición interactiva, persistencia y
construcción de PolygonZone. Generaliza a N zonas tipificadas lo que
examples/02_zona_prohibida hace para una sola.

Cada zona es un dict: {"nombre": str, "tipo": "segura"|"prohibida",
"puntos_norm": [[x, y], ...]} con coordenadas normalizadas 0-1 (igual
convención que zona.json del demo 02: sobrevive un cambio de resolución).
"""

import json
from pathlib import Path

import cv2
import numpy as np
import supervision as sv

from .fuentes import desnormalizar_puntos, normalizar_puntos

COLORES_TIPO = {
    "segura": sv.Color.GREEN,
    "prohibida": sv.Color.RED,
}
TIPOS_VALIDOS = set(COLORES_TIPO)

ZONAS_DEFAULT_NORM = [
    {"nombre": "zona_segura", "tipo": "segura",
     "puntos_norm": [[0.05, 0.3], [0.45, 0.3], [0.45, 0.9], [0.05, 0.9]]},
    {"nombre": "zona_prohibida", "tipo": "prohibida",
     "puntos_norm": [[0.55, 0.3], [0.95, 0.3], [0.95, 0.9], [0.55, 0.9]]},
]


def guardar_zonas(path, zonas, resolucion):
    Path(path).write_text(json.dumps({
        "zonas": zonas,
        "resolucion_origen": list(resolucion),
    }, indent=2, ensure_ascii=False))


def cargar_zonas(path):
    """Carga y valida un archivo de zonas. Lanza ValueError con un mensaje
    que identifica la zona y el campo si algo está mal."""
    datos = json.loads(Path(path).read_text())
    zonas = datos["zonas"] if isinstance(datos, dict) else datos
    for i, zona in enumerate(zonas):
        faltantes = [c for c in ("nombre", "tipo", "puntos_norm") if c not in zona]
        if faltantes:
            raise ValueError(
                f"Zona #{i} ({zona.get('nombre', '?')!r}): faltan campos {faltantes}")
        if zona["tipo"] not in TIPOS_VALIDOS:
            raise ValueError(
                f"Zona {zona['nombre']!r}: tipo {zona['tipo']!r} invalido "
                f"(opciones: {', '.join(sorted(TIPOS_VALIDOS))})")
        if len(zona["puntos_norm"]) < 3:
            raise ValueError(
                f"Zona {zona['nombre']!r}: necesita al menos 3 puntos, "
                f"tiene {len(zona['puntos_norm'])}")
    return zonas


def crear_polygon_zones(zonas, resolucion):
    """Construye sv.PolygonZone + PolygonZoneAnnotator por cada zona.
    Devuelve una lista nueva; no modifica los dicts de entrada."""
    resultado = []
    for zona in zonas:
        poligono = desnormalizar_puntos(zona["puntos_norm"], resolucion)
        zona_sv = sv.PolygonZone(polygon=poligono,
                                 triggering_anchors=[sv.Position.BOTTOM_CENTER])
        anotador = sv.PolygonZoneAnnotator(
            zone=zona_sv, color=COLORES_TIPO[zona["tipo"]],
            thickness=2, text_scale=0.7)
        idx_top = int(np.argmin(poligono[:, 1]))
        punto_etiqueta = (int(poligono[idx_top][0]),
                          max(int(poligono[idx_top][1]) - 10, 15))
        resultado.append({**zona, "zona_sv": zona_sv, "anotador": anotador,
                          "punto_etiqueta": punto_etiqueta})
    return resultado


def dibujar_poligono_interactivo(frame, titulo):
    """Congela el cuadro y deja dibujar un polígono con el mouse.
    click izquierdo = vértice, Enter confirma (mínimo 3 puntos), 'r' rehace."""
    puntos = []

    def click(evento, x, y, _flags, _param):
        if evento == cv2.EVENT_LBUTTONDOWN:
            puntos.append((x, y))

    cv2.namedWindow(titulo)
    cv2.setMouseCallback(titulo, click)
    while True:
        vista = frame.copy()
        if len(puntos) > 1:
            cv2.polylines(vista, [np.array(puntos)], False, (0, 0, 255), 2)
        for p in puntos:
            cv2.circle(vista, p, 5, (0, 0, 255), -1)
        cv2.imshow(titulo, vista)
        tecla = cv2.waitKey(30) & 0xFF
        if tecla == ord("r"):
            puntos.clear()
        elif tecla in (13, 10) and len(puntos) >= 3:
            break
    cv2.destroyWindow(titulo)
    return puntos


def _pedir_tipo():
    while True:
        tipo = input(f"Tipo ({'/'.join(sorted(TIPOS_VALIDOS))}): ").strip().lower()
        if tipo in TIPOS_VALIDOS:
            return tipo
        print(f"Tipo invalido: {tipo!r}. Opciones: {', '.join(sorted(TIPOS_VALIDOS))}")


def definir_zonas_interactivo(frame):
    """Loop: dibuja una zona, pide nombre y tipo, pregunta si sigue.
    Exige al menos 1 zona antes de devolver."""
    zonas = []
    alto, ancho = frame.shape[:2]
    while True:
        n = len(zonas) + 1
        puntos = dibujar_poligono_interactivo(
            frame, f"Dibuja zona #{n} (click=vertice, Enter=confirmar, r=rehacer)")
        nombre = input("Nombre de la zona: ").strip() or f"zona_{n}"
        tipo = _pedir_tipo()
        zonas.append({
            "nombre": nombre,
            "tipo": tipo,
            "puntos_norm": normalizar_puntos(puntos, (ancho, alto)),
        })
        if input("¿Agregar otra zona? (s/n): ").strip().lower() != "s":
            break
    return zonas


def obtener_zonas(args, cap, info):
    """Resuelve la lista de zonas según los args: --zonas archivo tiene
    prioridad; si no, --zonas-default o --sin-ventana usan el ejemplo fijo;
    si no, dispara el dibujo interactivo y guarda el resultado."""
    if args.zonas:
        return cargar_zonas(args.zonas)
    if args.zonas_default or args.sin_ventana:
        return ZONAS_DEFAULT_NORM
    ok, primer_frame = cap.read()
    if not ok:
        raise RuntimeError("No pude leer un cuadro para dibujar las zonas.")
    zonas = definir_zonas_interactivo(primer_frame)
    guardar_zonas("zonas.json", zonas, info.resolucion)
    print(f"{len(zonas)} zona(s) guardadas en zonas.json — reutilizalas con --zonas zonas.json")
    return zonas
