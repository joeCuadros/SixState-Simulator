"""Configuracion de pytest: hace visible el paquete six_state y restablece el modo fake."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from six_state.config import OperacionesCuanticas  # noqa: E402


@pytest.fixture(autouse=True)
def modo_fake():
    """Cada prueba arranca en modo fake con semilla fija."""
    OperacionesCuanticas.configurar(modo="fake", semilla=1)
    yield
    OperacionesCuanticas.configurar(modo="fake")
