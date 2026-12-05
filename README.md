# Employees and Labor Contracts API

REST API built with FastAPI that manages a company's employee directory and the labor contracts of
each employee. Data is stored in `empleados.json` (loaded on startup, saved after every write).
Developed with SDD: the specification is in [docs/spec.md](docs/spec.md) and the original request in
[docs/peticion_cliente.md](docs/peticion_cliente.md).

Repository: _to be provided_

## Requirements

- Python 3.13 or 3.14

## Installation

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Usage

```bash
python -m uvicorn app.main:app --reload
```

Interactive docs at http://127.0.0.1:8000/docs. The data file is `empleados.json`; its path can be
changed with the `EMPLEADOS_JSON` environment variable.

## Endpoints

| Method | Path                        | Description                                       |
| ------ | --------------------------- | ------------------------------------------------- |
| POST   | `/empleados`                | Create an employee (201)                          |
| GET    | `/empleados`                | List, with `cargo` and `activo` filters           |
| GET    | `/empleados/{id}`           | Detail (404 if not found)                         |
| PUT    | `/empleados/{id}`           | Update                                            |
| DELETE | `/empleados/{id}`           | Soft delete (`activo=false`)                      |
| POST   | `/empleados/{id}/contratos` | Register a contract                               |
| GET    | `/empleados/{id}/contratos` | List contracts, with `vencidos=true` filter       |

Roles (`cargo`): `desarrollador`, `analista`, `manager`, `soporte`. Contract types (`tipo`):
`indefinido`, `temporal`, `practicas`.

## Tests and type checking

```bash
python -m pytest -v
python -m mypy app
```

## Project layout

```text
app/            main.py, models.py, storage.py, routers/empleados.py, routers/contratos.py
tests/          test_empleados.py, test_contratos.py
docs/           peticion_cliente.md, spec.md, tareas.md
```

## Delivery

`actmod2_nombre_apellido.zip` containing the project, `requirements.txt` and `README.md`, without
`.venv` or `__pycache__`.
