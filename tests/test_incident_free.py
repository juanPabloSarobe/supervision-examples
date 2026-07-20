"""Tests del cliente incident-free: armado de payload sin red.

Se prueba ``_armar_payload`` directo y el wrapper con ``_post`` stubbeado
(``en_hilo=False``), así no hace falta el dashboard corriendo.
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comun.incident_free import ClienteIncidentFree


def crear_cliente():
    # ruta inexistente -> usa CONFIG_DEFAULT (datos simulados de demo)
    return ClienteIncidentFree(ruta_config="no-existe.json")


def test_payload_generico_zona_prohibida():
    cliente = crear_cliente()
    payload = cliente._armar_payload(
        "Cámara: persona (track 7) en zona prohibida 'zona_riesgo'",
        categoria=2, subitem="c", num_personas=1, snapshot=None,
        duracion_seg=6.2, acciones_correctivas=None,
        fuente="supervision-examples/02_zona_prohibida",
    )
    obs = payload["observacion"]
    assert obs["categoria"] == 2
    assert obs["subitem"] == "c"
    assert obs["canal"] == "camara"
    assert obs["tipo"] == "inseguro"
    assert "incumplimiento sostenido 6 s" in obs["observacion"]
    assert obs["prioridad"] == "rojo"  # severidad 3 en CONFIG_DEFAULT
    raw = json.loads(obs["raw_llm_json"])
    assert raw["fuente"] == "supervision-examples/02_zona_prohibida"
    assert raw["duracion_seg"] == 6.2
    assert "foto_base64" not in payload


def test_wrapper_sin_casco_mantiene_payload_del_demo_03():
    cliente = crear_cliente()
    capturados = []
    cliente._post = lambda payload: capturados.append(payload)
    cliente.enviar_sin_casco(
        "Cámara: persona sin casco (track 3) en zona operativa",
        num_personas=1, duracion_seg=10.4, en_hilo=False,
    )
    obs = capturados[0]["observacion"]
    assert obs["categoria"] == 3
    assert obs["subitem"] == "a"
    assert "incumplimiento sostenido 10 s" in obs["observacion"]
    assert obs["acciones_correctivas"] == (
        "Alerta automática del sistema de visión; aviso al supervisor "
        "de turno"
    )
    raw = json.loads(obs["raw_llm_json"])
    assert raw["fuente"] == "supervision-examples/03_epp"


def test_snapshot_viaja_como_foto_base64():
    cliente = crear_cliente()
    imagen = np.zeros((32, 32, 3), dtype=np.uint8)
    payload = cliente._armar_payload(
        "test", categoria=2, subitem="c", num_personas=1, snapshot=imagen,
        duracion_seg=None, acciones_correctivas=None, fuente=None,
    )
    assert payload["foto_mime"] == "image/jpeg"
    assert payload["observacion"]["origen"] == "foto"
    assert len(payload["foto_base64"]) > 0
