"""Cliente HTTP para el sistema incident-free_systemic_learning.

Envía observaciones al mismo endpoint que usa el bot de WhatsApp
(``POST /api/bot/persist`` del dashboard), con ``canal: "camara"`` para que
en los KPIs se distinga qué reportó una persona y qué reportó una cámara.
El snapshot anotado viaja en base64 y queda como foto de evidencia.
Sirve para cualquier observación de cámara (falta de casco del demo 03,
zona prohibida del demo 02) vía ``enviar_observacion``.

Los datos que la cámara no puede saber (lugar, servicio_obra, personal,
severidad) salen de un ``camara.json`` opcional junto al demo; sin archivo
se usan valores de demostración que coinciden con los seeds del dashboard.

Filosofía de fallos: si el dashboard no está corriendo se loguea el error y
el demo sigue — el evento igual queda en el registro local (jsonl/CSV).
El POST corre en un hilo aparte para no congelar el video en vivo.
"""

import base64
import hashlib
import hmac
import json
import threading
from datetime import datetime
from pathlib import Path

import cv2
import requests

CONFIG_DEFAULT = {
    "api_url": "http://localhost:3000/api/bot/persist",
    "camara_id": "cam-demo-01",
    "secreto": "secreto-demo-camaras",
    "lugar": "Zona de prueba (webcam)",
    "servicio_obra": "Perforación Pozo A",   # existe en los seeds del dashboard
    "personal": "propio",
    "severidad": 3,
    "timeout_seg": 5,
}

# Regla determinista del sistema incident-free: severidad alta = rojo
PRIORIDAD_POR_SEVERIDAD = {1: "verde", 2: "amarillo", 3: "rojo", 4: "rojo"}


class ClienteIncidentFree:
    def __init__(self, ruta_config="camara.json"):
        self.config = dict(CONFIG_DEFAULT)
        ruta = Path(ruta_config)
        if ruta.exists():
            self.config.update(json.loads(ruta.read_text(encoding="utf-8")))
            print(f"[incident-free] configuración cargada de {ruta}")
        else:
            print(f"[incident-free] sin {ruta}: usando datos simulados de demo")
        # La cámara es "un observador más": identidad anónima estable, igual
        # que el hash de teléfono de los reporteros humanos.
        self.reporter_hash = hmac.new(
            self.config["secreto"].encode(),
            self.config["camara_id"].encode(),
            hashlib.sha256,
        ).hexdigest()[:32]
        print(f"[incident-free] destino: {self.config['api_url']} "
              f"(cámara {self.config['camara_id']})")

    def enviar_observacion(self, descripcion, *, categoria, subitem,
                           num_personas=1, snapshot=None, duracion_seg=None,
                           acciones_correctivas=None, fuente=None,
                           en_hilo=True):
        """Arma y envía una observación genérica de cámara.

        ``categoria``/``subitem`` son los de la tarjeta POSS (ej.: 3/"a" =
        EPP cabeza, 2/"c" = atrapado dentro/sobre/entre). ``snapshot`` es
        el cuadro anotado (BGR); viaja como foto de evidencia. Con
        ``en_hilo`` el POST no bloquea el loop de video; el resultado
        (folio o error) se informa por consola cuando llega.
        """
        payload = self._armar_payload(
            descripcion, categoria=categoria, subitem=subitem,
            num_personas=num_personas, snapshot=snapshot,
            duracion_seg=duracion_seg,
            acciones_correctivas=acciones_correctivas, fuente=fuente,
        )
        if en_hilo:
            threading.Thread(target=self._post, args=(payload,),
                             daemon=True).start()
            return None
        return self._post(payload)

    def enviar_sin_casco(self, descripcion, *, num_personas=1, snapshot=None,
                         duracion_seg=None, en_hilo=True):
        """Wrapper de compatibilidad del demo 03 (categoría 3a, EPP cabeza)."""
        return self.enviar_observacion(
            descripcion, categoria=3, subitem="a",
            num_personas=num_personas, snapshot=snapshot,
            duracion_seg=duracion_seg,
            fuente="supervision-examples/03_epp", en_hilo=en_hilo,
        )

    def _armar_payload(self, descripcion, *, categoria, subitem,
                       num_personas, snapshot, duracion_seg,
                       acciones_correctivas, fuente):
        severidad = int(self.config["severidad"])
        detalle = descripcion
        if duracion_seg is not None:
            detalle += f" — incumplimiento sostenido {duracion_seg:.0f} s"
        if acciones_correctivas is None:
            acciones_correctivas = ("Alerta automática del sistema de "
                                    "visión; aviso al supervisor de turno")
        payload = {
            "reporter_hash": self.reporter_hash,
            "observacion": {
                "canal": "camara",
                "observacion": detalle,
                "lugar": self.config["lugar"],
                "servicio_obra": self.config["servicio_obra"],
                "fecha_obs": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "tipo": "inseguro",
                "categoria": int(categoria),
                "subitem": subitem,
                "personal": self.config["personal"],
                "num_personas": int(num_personas),
                "severidad": severidad,
                "prioridad": PRIORIDAD_POR_SEVERIDAD[severidad],
                "acciones_correctivas": acciones_correctivas,
                "raw_llm_json": json.dumps({
                    "fuente": fuente,
                    "camara_id": self.config["camara_id"],
                    "duracion_seg": duracion_seg,
                }),
            },
        }
        if snapshot is not None:
            ok, jpg = cv2.imencode(".jpg", snapshot,
                                   [cv2.IMWRITE_JPEG_QUALITY, 85])
            if ok:
                payload["foto_base64"] = base64.b64encode(jpg).decode("ascii")
                payload["foto_mime"] = "image/jpeg"
                payload["observacion"]["origen"] = "foto"
        return payload

    def _post(self, payload):
        try:
            resp = requests.post(self.config["api_url"], json=payload,
                                 timeout=self.config["timeout_seg"])
            resp.raise_for_status()
            datos = resp.json()
            print(f"[incident-free] ✓ observación registrada: "
                  f"{datos.get('folio')} (foto: {datos.get('foto_path')})")
            return datos
        except requests.RequestException as exc:
            print(f"[incident-free] ✗ no se pudo enviar (¿dashboard corriendo "
                  f"en {self.config['api_url']}?): {exc}")
            return None
