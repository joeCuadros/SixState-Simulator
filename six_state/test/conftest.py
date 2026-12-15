"""Configuracion de pytest: aisla las pruebas del .env del usuario."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from six_state.config import OperacionesCuanticas  # noqa: E402


@pytest.fixture(autouse=True)
def entorno_aislado(monkeypatch):
    """
    Cada prueba arranca en modo fake, backend aer ideal, sin token y con semilla
    fija, sin importar lo que diga el .env. Se usan cadenas vacias (no delenv)
    porque el lector del .env solo rellena variables que no existen.
    """
    monkeypatch.setenv("SIXSTATE_MODO", "fake")
    monkeypatch.setenv("SIXSTATE_BACKEND", "aer")
    monkeypatch.setenv("SIXSTATE_IBM_TOKEN", "")
    monkeypatch.setenv("SIXSTATE_SEMILLA", "")
    OperacionesCuanticas.recargar_entorno()
    OperacionesCuanticas.configurar(semilla=1)
    yield
    OperacionesCuanticas.recargar_entorno()