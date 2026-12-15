"""
Mini ejemplo del protocolo Six-State.

Ejecutar desde la carpeta que contiene six_state/ o desde dentro de ella:
    python main.py
Corre dos sesiones, canal limpio y canal con Eve, con el modo y backend definidos en el .env.
"""

import os
import sys

# Permite ejecutar este archivo directamente sin instalar el paquete.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from six_state.config import OperacionesCuanticas  # noqa: E402
from six_state.sixstate import SixState  # noqa: E402


def main() -> None:
    # Modo, backend, token y semilla se leen solo del .env (o del entorno del sistema).
    print(f"Modo cuantico: {OperacionesCuanticas.modo()} "
          f"(backend: {OperacionesCuanticas.backend_nombre()})")

    print("=== Sesion 1: canal sin espia ===")
    SixState(n_qubits=300, semilla=7, max_filas_tabla=20).ejecutar(mensaje="Hola")

    print("\n=== Sesion 2: Eve intercepta todos los qubits ===")
    SixState(n_qubits=300, con_eve=True, semilla=7, max_filas_tabla=20).ejecutar(mensaje="Hola")


if __name__ == "__main__":
    main()
