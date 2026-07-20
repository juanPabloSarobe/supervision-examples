"""Verificación del contrato de eventos sin modelo, video ni red.

Ejercita el corazón compartido de los demos (zonas -> PolygonZone ->
RegistroEventos -> JSONL/CSV/snapshots) con una trayectoria sintética: una
"persona" (track 7) camina de la zona segura a la prohibida y sale del
cuadro. No descarga nada, así que corre en cualquier entorno donde
`pip install -r requirements.txt` haya funcionado — incluso con políticas
de red que bloquean los pesos YOLO y los videos de muestra (ver
docs/trabajo-remoto.md).

Uso:
    python verificar_contrato.py
"""

import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import supervision as sv

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun.eventos import RegistroEventos
from comun.taxonomia_poss import TAXONOMIA_POSS
from comun.zonas import (ZONAS_DEFAULT_NORM, cargar_zonas,
                         crear_polygon_zones, guardar_zonas)

RES = (640, 480)
FPS = 30.0


def deteccion(cx, cy, tracker_id=7):
    """Una caja 40x100 con el ancla BOTTOM_CENTER en (cx, cy) — el mismo
    punto de apoyo que usan los demos para decidir si alguien está adentro."""
    return sv.Detections(
        xyxy=np.array([[cx - 20, cy - 100, cx + 20, cy]], dtype=float),
        class_id=np.array([0]),
        confidence=np.array([0.9]),
        tracker_id=np.array([tracker_id]),
    )


def main():
    tmp = Path(tempfile.mkdtemp(prefix="verificacion_"))

    # 1. Zonas: persistencia ida y vuelta + construcción de PolygonZone
    guardar_zonas(tmp / "zonas.json", ZONAS_DEFAULT_NORM, RES)
    zonas = crear_polygon_zones(cargar_zonas(tmp / "zonas.json"), RES)
    assert [z["nombre"] for z in zonas] == ["zona_segura", "zona_prohibida"]
    print(f"[ok] zonas: guardar/cargar/construir {len(zonas)} zonas @ {RES[0]}x{RES[1]}")

    # 2. Trayectoria: 90 cuadros (3 s de video) de izquierda a derecha
    registro = RegistroEventos(demo="verificacion_contrato",
                               dir_salida=tmp / "salida")
    frame_negro = np.zeros((RES[1], RES[0], 3), dtype=np.uint8)
    for i, cx in enumerate(np.linspace(100, 620, 90)):
        t_seg = i / FPS
        det = deteccion(cx, 300)
        for z in zonas:
            adentro = bool(z["zona_sv"].trigger(det)[0])
            clave = f"7@{z['nombre']}"
            if adentro:
                es_prohibida = z["tipo"] == "prohibida"
                registro.ingreso(
                    clave, f"Persona (track 7) ingresó a {z['nombre']}",
                    categoria_poss="2c" if es_prohibida else None,
                    tipo_acto="acto_inseguro" if es_prohibida else None,
                    tracker_id=7, t_seg=t_seg, frame_idx=i,
                    snapshot=frame_negro)
            elif registro.estado_abierto(clave):
                registro.egreso(clave,
                                f"Persona (track 7) salió de {z['nombre']}",
                                t_seg=t_seg, frame_idx=i)
    registro.cerrar(t_seg=90 / FPS)

    # 3. Validar el contrato de salida
    eventos = [json.loads(linea) for linea in
               (tmp / "salida" / "eventos.jsonl").read_text().splitlines()]
    assert len(eventos) == 4, \
        f"esperaba 4 eventos (2 pares ingreso/egreso), hay {len(eventos)}"
    for ev in eventos:
        assert ev["categoria_poss"] is None or ev["categoria_poss"] in TAXONOMIA_POSS
        assert ev["source"] == "camera"
    egresos = [ev for ev in eventos if ev["tipo"] == "egreso"]
    assert egresos and all(ev["duracion_seg"] is not None and ev["duracion_seg"] > 0
                           for ev in egresos)
    snapshots = [ev["snapshot"] for ev in eventos if ev["snapshot"]]
    assert snapshots and Path(snapshots[0]).exists(), "falta el snapshot de evidencia"
    filas_csv = (tmp / "salida" / "registro.csv").read_text().splitlines()
    assert len(filas_csv) == 1 + len(eventos)

    print(f"[ok] eventos: {len(eventos)} líneas JSONL válidas, "
          f"CSV con {len(filas_csv) - 1} filas, snapshot presente")
    for ev in eventos:
        print(f"     {ev['tipo']:8s} {ev['clave']:18s} "
              f"cat={str(ev['categoria_poss']):5s} dur={ev['duracion_seg']}")
    print(f"[ok] contrato de eventos íntegro (salida en {tmp})")


if __name__ == "__main__":
    main()
