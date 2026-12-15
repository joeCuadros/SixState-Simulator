"""
Lectura de la configuracion desde variables de entorno y un archivo .env.

El archivo .env vive en la raiz del repositorio (la carpeta que contiene a
six_state/). Se lee con una funcion propia, sin dependencias externas. Una
variable que ya exista en el entorno del sistema tiene prioridad sobre el .env.
"""

import os
from dataclasses import dataclass
from typing import Optional

RAIZ_REPOSITORIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cargar_env(ruta: Optional[str] = None) -> None:
    """Carga lineas CLAVE=VALOR del .env en os.environ sin pisar valores existentes."""
    ruta = ruta or os.path.join(RAIZ_REPOSITORIO, ".env")
    if not os.path.isfile(ruta):
        return
    with open(ruta, encoding="utf-8") as archivo:
        for linea in archivo:
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            clave, valor = linea.split("=", 1)
            os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


@dataclass
class ConfiguracionEntorno:
    """Parametros globales del paquete, leidos del entorno."""

    modo: str = "fake"            # "fake" (backend simulado de Qiskit) o "real" (hardware IBM)
    backend: str = "FakeManilaV2"  # modo fake: "aer" o clase fake; modo real: dispositivo IBM
    ibm_token: str = ""           # solo para el modo real
    semilla: Optional[int] = None  # None = sin semilla


def leer_configuracion() -> ConfiguracionEntorno:
    """Lee el .env y devuelve la configuracion efectiva."""
    cargar_env()
    semilla = os.environ.get("SIXSTATE_SEMILLA", "").strip()
    return ConfiguracionEntorno(
        modo=os.environ.get("SIXSTATE_MODO", "fake").strip().lower(),
        backend=os.environ.get("SIXSTATE_BACKEND", "FakeManilaV2").strip(),
        ibm_token=os.environ.get("SIXSTATE_IBM_TOKEN", "").strip(),
        semilla=int(semilla) if semilla else None,
    )
