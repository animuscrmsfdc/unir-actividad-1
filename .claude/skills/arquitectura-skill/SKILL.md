---
name: arquitectura-skill
description: Crea el esqueleto vacío de un proyecto Python/FastAPI (app/, tests/, storage con configurar, reset y recargar) para que los tests puedan importar el proyecto y fallen por una aserción, no por un ImportError. Úsala después de generar spec.md y tareas.md, o cuando se pida crear la estructura de carpetas del proyecto.
---

# Esqueleto vacío FastAPI

La estructura de carpetas completa está en `AGENTS.md` (sección "Estructura del proyecto"). Aquí solo se crea lo mínimo para que los tests puedan **importar** el proyecto y fallar por la razón correcta (una aserción), no por un `ImportError`.

## Ficheros

- `app/__init__.py`, `app/routers/__init__.py` y `tests/__init__.py`: vacíos.
- `app/main.py`:

```python
from fastapi import FastAPI

app = FastAPI(title="...")
```

- `app/storage.py`:

```python
def configurar(ruta):
    pass


def reset():
    pass


def recargar():
    pass
```

`configurar` y `recargar` solo se crean si la spec los incluye en su "Contrato para los tests": los tests de persistencia los necesitan y sin ellos fallarían con `AttributeError` en vez de por una aserción.

Sustituye `"..."` por el título real de la API. Nada más: ni modelos, ni endpoints, ni `app/routers/empleados.py` ni `app/routers/contratos.py`, ni lógica en las funciones de `storage.py`, ni `tests/conftest.py` ni tests (son del tester y del desarrollador). Sin anotaciones de tipo, comentarios ni docstrings (reglas de `AGENTS.md`).
