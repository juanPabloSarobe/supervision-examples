"""Registro de eventos con la taxonomía POSS016-F1.

Todos los demos loggean por acá. Cada evento es una línea JSON en
``salida/eventos.jsonl`` (más un CSV resumido y un snapshot anotado del
cuadro). El contrato está pensado para la integración futura con el sistema
incident-free: los eventos de cámara se insertarían en su base con
``source: "camera"``, como un observador más que nunca se cansa.

Tipos de evento:
- ``puntual``: algo que ocurre y termina (un cruce de línea, un exceso de
  velocidad).
- ``ingreso`` / ``egreso``: par que delimita un estado (persona dentro de una
  zona, persona sin casco). JSONL es append-only, así que la duración no se
  "completa" sobre el ingreso: viaja en el egreso (``duracion_seg``) y el
  consumidor los correlaciona por ``clave`` (tracker_id + zona).

``categoria_poss`` es nullable: los eventos operativos neutros (conteo
vehicular) llevan ``None`` y no ensucian la estadística de observaciones de
seguridad. Si viene, debe ser una clave válida de ``TAXONOMIA_POSS``.
"""

import csv
import json
from datetime import datetime
from pathlib import Path

import cv2

from .taxonomia_poss import TAXONOMIA_POSS, TIPOS_ACTO

CAMPOS_CSV = [
    "timestamp", "demo", "tipo", "categoria_poss", "tipo_acto",
    "tracker_id", "duracion_seg", "descripcion",
]


class RegistroEventos:
    def __init__(self, demo: str, dir_salida="salida"):
        self.demo = demo
        self.dir_salida = Path(dir_salida)
        self.dir_snapshots = self.dir_salida / "eventos"
        self.dir_snapshots.mkdir(parents=True, exist_ok=True)

        self._ruta_jsonl = self.dir_salida / "eventos.jsonl"
        self._ruta_csv = self.dir_salida / "registro.csv"
        csv_nuevo = not self._ruta_csv.exists()
        self._csv_fh = open(self._ruta_csv, "a", newline="", encoding="utf-8")
        self._csv = csv.DictWriter(self._csv_fh, fieldnames=CAMPOS_CSV, extrasaction="ignore")
        if csv_nuevo:
            self._csv.writeheader()

        self._contador = 0
        # Estados abiertos: clave -> (t_ingreso_seg, datos del ingreso)
        self._activos: dict = {}
        # Totales de esta corrida (el jsonl acumula entre corridas)
        self._conteo: dict = {}

    # ------------------------------------------------------------------ API

    def puntual(self, descripcion, *, categoria_poss=None, tipo_acto=None,
                tracker_id=None, t_seg=None, frame_idx=None, datos=None,
                snapshot=None):
        """Registra un evento puntual (cruce de línea, exceso de velocidad)."""
        return self._emitir("puntual", descripcion, categoria_poss, tipo_acto,
                            tracker_id, t_seg, frame_idx, datos, snapshot)

    def ingreso(self, clave, descripcion, *, categoria_poss=None,
                tipo_acto=None, tracker_id=None, t_seg=None, frame_idx=None,
                datos=None, snapshot=None):
        """Abre un estado (ej.: track 17 entró a la zona). Devuelve el evento,
        o None si el estado ya estaba abierto (anti-repetición: la histéresis
        de cuadros la maneja cada demo; acá solo se evita duplicar)."""
        if clave in self._activos:
            return None
        evento = self._emitir("ingreso", descripcion, categoria_poss,
                              tipo_acto, tracker_id, t_seg, frame_idx,
                              dict(datos or {}, clave=str(clave)), snapshot)
        self._activos[clave] = (t_seg, evento)
        return evento

    def egreso(self, clave, descripcion, *, t_seg=None, frame_idx=None,
               datos=None, snapshot=None):
        """Cierra un estado abierto y emite el egreso con ``duracion_seg``."""
        if clave not in self._activos:
            return None
        t_ingreso, ev_ingreso = self._activos.pop(clave)
        duracion = None
        if t_seg is not None and t_ingreso is not None:
            duracion = round(t_seg - t_ingreso, 1)
        return self._emitir("egreso", descripcion,
                            ev_ingreso.get("categoria_poss"),
                            ev_ingreso.get("tipo_acto"),
                            ev_ingreso.get("tracker_id"), t_seg, frame_idx,
                            dict(datos or {}, clave=str(clave)), snapshot,
                            duracion_seg=duracion)

    def estado_abierto(self, clave):
        return clave in self._activos

    def segundos_abierto(self, clave, t_seg):
        """Segundos que lleva abierto un estado, o None si no está abierto."""
        if clave not in self._activos or t_seg is None:
            return None
        t_ingreso, _ = self._activos[clave]
        if t_ingreso is None:
            return None
        return t_seg - t_ingreso

    def cerrar(self, t_seg=None):
        """Cierra los estados que quedaron abiertos (fin del video / tecla q)."""
        for clave in list(self._activos):
            self.egreso(clave, "Cierre de sesión con estado abierto", t_seg=t_seg)
        self._csv_fh.close()

    def resumen(self):
        """Totales por (tipo, categoria) de los eventos de esta corrida."""
        return dict(self._conteo)

    # ------------------------------------------------------------- interno

    def _emitir(self, tipo, descripcion, categoria_poss, tipo_acto,
                tracker_id, t_seg, frame_idx, datos, snapshot,
                duracion_seg=None):
        if categoria_poss is not None and categoria_poss not in TAXONOMIA_POSS:
            raise ValueError(f"categoria_poss inválida: {categoria_poss!r}")
        if tipo_acto is not None and tipo_acto not in TIPOS_ACTO:
            raise ValueError(f"tipo_acto inválido: {tipo_acto!r}")

        self._contador += 1
        ruta_snapshot = None
        if snapshot is not None:
            ruta_snapshot = str(self.dir_snapshots / f"ev_{self._contador:06d}.jpg")
            cv2.imwrite(ruta_snapshot, snapshot)

        evento = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "demo": self.demo,
            "tipo": tipo,
            "categoria_poss": categoria_poss,
            "categoria_poss_texto": TAXONOMIA_POSS.get(categoria_poss),
            "tipo_acto": tipo_acto,
            "descripcion": descripcion,
            "tracker_id": int(tracker_id) if tracker_id is not None else None,
            "duracion_seg": duracion_seg,
            "t_seg": round(t_seg, 2) if t_seg is not None else None,
            "frame": frame_idx,
            "source": "camera",
            "snapshot": ruta_snapshot,
        }
        if datos:
            evento.update(datos)

        with open(self._ruta_jsonl, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(evento, ensure_ascii=False) + "\n")
        self._csv.writerow(evento)
        self._csv_fh.flush()
        k = (tipo, categoria_poss or "-")
        self._conteo[k] = self._conteo.get(k, 0) + 1
        return evento
