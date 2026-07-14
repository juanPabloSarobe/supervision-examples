"""Zonas (geocercas) múltiples: definición interactiva, persistencia y
construcción de PolygonZone. Generaliza a N zonas tipificadas lo que
examples/02_zona_prohibida hace para una sola.

Cada zona es un dict: {"nombre": str, "tipo": "segura"|"prohibida",
"puntos_norm": [[x, y], ...]} con coordenadas normalizadas 0-1 (igual
convención que zona.json del demo 02: sobrevive un cambio de resolución).
"""

import json
from pathlib import Path

import numpy as np
import supervision as sv

from .fuentes import desnormalizar_puntos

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
