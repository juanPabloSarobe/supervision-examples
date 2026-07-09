"""Taxonomía de la tarjeta de observaciones POSS016-F1 (Rev.02, 2014 — SIMA).

Transcripta de la tarjeta física. Es el vocabulario común entre los eventos
que emiten las cámaras (este proyecto) y las observaciones humanas del
sistema incident-free: el día que se integren, hablan el mismo idioma.
"""

TAXONOMIA_POSS = {
    # 1 - Reacciones de las Personas
    "1a": "Reacciones de las Personas — Dejan el Sitio",
    "1b": "Reacciones de las Personas — Interrumpen sus Tareas",
    "1c": "Reacciones de las Personas — Reorganizan el Trabajo/Cambian de Posición",
    "1d": "Reacciones de las Personas — Aplican Precauciones",
    "1e": "Reacciones de las Personas — Cambian de Herramientas",
    # 2 - Posiciones de las Personas
    "2a": "Posiciones de las Personas — Absorber-Inhalar Sustancias Químicas",
    "2b": "Posiciones de las Personas — Golpea contra/Golpeado por",
    "2c": "Posiciones de las Personas — Atrapado dentro, sobre o entre",
    "2d": "Posiciones de las Personas — Caídas",
    "2e": "Posiciones de las Personas — Sobre esfuerzo",
    # 3 - Equipos de Protección Personal
    "3a": "EPP — Cabeza",
    "3b": "EPP — Oídos y Ojos",
    "3c": "EPP — Cara y Aparato Respiratorio",
    "3d": "EPP — Manos y Brazos",
    "3e": "EPP — Pies y Piernas",
    "3f": "EPP — Protección contra Caídas",
    "3g": "EPP — Protección contra Incendios",
    "3h": "EPP — Indumentaria de Trabajo",
    # 4 - Herramientas y Equipos
    "4a": "Herramientas y Equipos — Inadecuados",
    "4b": "Herramientas y Equipos — Defectuosos o Inseguros",
    "4c": "Herramientas y Equipos — Usados Incorrectamente",
    # 5 - Procedimientos
    "5a": "Procedimientos — No Existen",
    "5b": "Procedimientos — No se Respetan",
    "5c": "Procedimientos — No se Comprenden",
    "5d": "Procedimientos — No son Adecuados para el Trabajo",
    # 6 - Orden y Aseo
    "6a": "Orden y Aseo — Estándares Inadecuados",
    "6b": "Orden y Aseo — Bancos de Trabajo y Cajas de Herramientas",
    "6c": "Orden y Aseo — Corredores, Pasillos, Oficinas y Comedores",
    "6d": "Orden y Aseo — Almacenamiento de Materiales",
    # 7 - Vehicular
    "7a": "Vehicular — Acto Inseguro",
    "7b": "Vehicular — Condición Insegura",
    # 8 - Ambiente
    "8a": "Ambiente — Clasificación de Residuos",
    "8b": "Ambiente — Fugas - Derrames - Emisiones",
    "8c": "Ambiente — Uso de Recurso Natural",
    "8d": "Ambiente — Condición Climática Insegura",
    # 9 - Productos Químicos
    "9a": "Productos Químicos — Identificación de Productos Químicos",
    "9b": "Productos Químicos — Hojas de Seguridad",
    # 10 - Instalaciones
    "10a": "Instalaciones — Inexistentes-Defectuosas-Inseguras",
    # 11 - Otros
    "11": "Otros",
}

# La tarjeta clasifica cada observación en una de estas tres.
TIPOS_ACTO = ("acto_inseguro", "acto_seguro", "no_audita")
