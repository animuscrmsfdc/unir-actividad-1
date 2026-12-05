# Petición del cliente: Directorio de empleados y contratos con FastAPI

Fuente: `PA01_act1.pdf` (Programa Avanzado en Inteligencia Artificial para Programar, Actividad 1 del módulo 2). Caso práctico individual.

## Contexto

Desarrollar una API REST en Python 3.13 o 3.14 con FastAPI que administre un directorio de empleados de una empresa y los contratos laborales asociados a cada uno. Es un caso práctico distinto al proyecto integrador del programa (gestor de tareas), pensado para ejercitar de forma aislada el diseño de una API REST estructurada en varios archivos, los modelos Pydantic y las pruebas con pytest.

## Objetivos

- Diseñar una API REST con FastAPI organizada en múltiples archivos (routers, modelos, almacenamiento).
- Modelar empleados y contratos laborales con Pydantic, incluyendo validaciones y enumeraciones.
- Persistir los datos en un fichero `empleados.json` (lectura y escritura) o en memoria.
- Implementar endpoints CRUD para empleados y endpoints específicos para gestionar sus contratos.
- Cubrir el código con pruebas unitarias usando pytest y TestClient de FastAPI.

## Enunciado

Crear un proyecto Python 3.13 o 3.14 que exponga una API REST con FastAPI y persistencia en JSON.

### Estructura recomendada

| Fichero                    | Contenido                                                                   |
| -------------------------- | --------------------------------------------------------------------------- |
| `main.py`                  | Arranque de FastAPI y registro de routers.                                  |
| `models.py`                | Modelos Pydantic `Empleado`, `Contrato` y enums de cargo y tipo de contrato. |
| `routers/empleados.py`     | Endpoints de empleados.                                                     |
| `routers/contratos.py`     | Endpoints de contratos asociados a cada empleado.                           |
| `storage.py`               | Funciones de carga y guardado contra `empleados.json`.                      |
| `tests/test_empleados.py`  | Pruebas con pytest y TestClient.                                            |
| `tests/test_contratos.py`  | Pruebas con pytest y TestClient.                                            |

### Modelos

**Empleado** (al menos estos campos):

- `id`: entero o UUID.
- `nombre`
- `email`
- `cargo`: enum con los valores `desarrollador`, `analista`, `manager`, `soporte`.
- `activo`: bool.

**Contrato**:

- `id_contrato`
- `id_empleado`
- `fecha_inicio`
- `fecha_fin`
- `salario_anual`: float.
- `tipo`: enum con los valores `indefinido`, `temporal`, `practicas` (en el PDF: "prácticas").

### Endpoints REST

| Método y ruta                    | Descripción                                                                     |
| -------------------------------- | ------------------------------------------------------------------------------- |
| `POST /empleados`                | Alta de empleado. Devuelve 201.                                                 |
| `GET /empleados`                 | Listado. Permite filtrar por `cargo` o por `activo` con query params.           |
| `GET /empleados/{id}`            | Detalle. Devuelve 404 si no existe.                                             |
| `PUT /empleados/{id}`            | Actualización.                                                                  |
| `DELETE /empleados/{id}`         | Baja lógica (poner `activo=False`).                                             |
| `POST /empleados/{id}/contratos` | Registrar un contrato para un empleado.                                         |
| `GET /empleados/{id}/contratos`  | Listar contratos del empleado, con filtro `vencidos=true`.                      |

### Almacenamiento

Configurar el almacenamiento para que cada operación de escritura persista en `empleados.json` (carga al iniciar, guarda tras cada cambio).

### Pruebas

Escribir al menos cuatro pruebas con pytest que cubran:

1. Alta correcta de empleado.
2. Validación rechazada (email inválido o cargo no permitido).
3. Listado con filtros.
4. Registro de contrato asociado a un empleado existente.

### Opcional

Quien lo prefiera puede usar Flask + Pydantic en lugar de FastAPI. La estructura de archivos, los endpoints y las pruebas deben ser equivalentes.

## Extensión y formato de entrega

- Archivo comprimido `actmod2_nombre_apellido.zip` con la carpeta del proyecto, `requirements.txt` y `README.md`.
- Si el código se ha subido a un repositorio público, incluir el enlace en el README.
- No incluir entornos virtuales (`.venv`, `venv`) ni `__pycache__`.

## Criterios de evaluación

Total: 10 puntos (5 criterios de 2 puntos, 20 % cada uno).

| Criterio                                        | Descripción                                                                                                                                                                  | Puntos | Peso |
| ----------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ | ---- |
| 1. Modelo Empleado con FastAPI/Pydantic         | El modelo existe con los campos `id`, `nombre`, `email`, `cargo` (enum) y `activo`, y rechaza email inválido y cargo fuera del enum.                                         | 2      | 20 % |
| 2. Modelo Contrato y relación con Empleado      | El modelo existe con `id_contrato`, `id_empleado`, `fecha_inicio`, `fecha_fin`, `salario_anual` y `tipo` (enum), y se asocia a un empleado existente.                        | 2      | 20 % |
| 3. Endpoints CRUD de empleados                  | Existen y funcionan los cinco endpoints: POST, GET lista, GET por id, PUT, DELETE. POST devuelve 201, GET por id inexistente devuelve 404.                                   | 2      | 20 % |
| 4. Endpoints de contratos                       | Existen `POST /empleados/{id}/contratos` y `GET /empleados/{id}/contratos` con filtro `vencidos=true`. Ambos funcionan contra un empleado real.                              | 2      | 20 % |
| 5. Pruebas con pytest                           | Existen al menos cuatro pruebas con pytest y TestClient: alta correcta, validación rechazada, listado con filtros y registro de contrato. Todas pasan al ejecutar pytest.   | 2      | 20 % |
