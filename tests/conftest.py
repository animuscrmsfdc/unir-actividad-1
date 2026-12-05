import pytest
from fastapi.testclient import TestClient

from app import storage
from app.main import app


@pytest.fixture
def ruta_json(tmp_path):
    return tmp_path / "empleados.json"


@pytest.fixture(autouse=True)
def datos_limpios(ruta_json):
    storage.configurar(str(ruta_json))
    storage.reset()
    yield
    storage.reset()


@pytest.fixture
def client(datos_limpios):
    return TestClient(app, raise_server_exceptions=False)
