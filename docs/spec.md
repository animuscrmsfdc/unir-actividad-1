# SPEC — API de empleados y contratos laborales

**Versión:** 1.3
**Estado:** Borrador
**Última actualización:** 2026-12-04

## 1. Objetivo

Ofrecer una API REST que administre el directorio de empleados de una empresa y los contratos
laborales asociados a cada uno. La información DEBE conservarse entre reinicios en el fichero
`empleados.json`. La baja de un empleado es lógica: nunca se borra información.

## 2. Alcance

### Incluido

- Alta, listado (con filtros), detalle, actualización y baja lógica de empleados.
- Registro y listado de contratos de un empleado, con filtro de contratos vencidos.
- Persistencia en `empleados.json` (carga al iniciar, guardado tras cada escritura).
- Validaciones estrictas, escritura atómica del fichero y exclusión mutua en las escrituras.

### Fuera de alcance

- Autenticación, autorización y roles.
- Base de datos distinta de `empleados.json`.
- Endpoints no listados en la sección 5 (por ejemplo editar o borrar un contrato, o borrado físico de empleados).
- Paginación, ordenación configurable y búsqueda por texto.
- Validación de solapamiento entre contratos de un mismo empleado.
- Acceso concurrente de varios procesos al mismo fichero (solo se protege la concurrencia entre hilos de un proceso).

## 3. Stack

- Python 3.13 o 3.14.
- FastAPI, Pydantic v2 (con `email-validator`), uvicorn.
- Persistencia: `empleados.json` (carga única al iniciar, guardado tras cada cambio). La memoria es la copia de trabajo cargada del fichero: sirve las lecturas y recibe las escrituras. `empleados.json` es la fuente persistente y, si el guardado falla, la memoria se revierte (RN-17).
- Tests: pytest + TestClient (httpx). Tipos: mypy.

## 4. Modelo de datos

### Empleado

| Campo | Tipo | Obligatorio | Por defecto | Restricciones | Descripción |
|-------|------|-------------|-------------|---------------|-------------|
| id | int | Sí (generado) | — | >= 1, único, secuencial desde 1, nunca se reutiliza | Identificador asignado por la API |
| nombre | str | Sí | — | tras recortar espacios laterales: 2 a 100 caracteres | Nombre del empleado |
| email | str | Sí | — | email válido; único sin distinguir mayúsculas | Correo electrónico |
| cargo | enum `Cargo` | Sí | — | uno de los valores de 4.3 | Cargo |
| activo | bool | No | `true` | solo `true` o `false` (booleano JSON) | `false` = dado de baja |

### Contrato

| Campo | Tipo | Obligatorio | Por defecto | Restricciones | Descripción |
|-------|------|-------------|-------------|---------------|-------------|
| id_contrato | int | Sí (generado) | — | >= 1, único entre todos los contratos, secuencial desde 1, nunca se reutiliza | Identificador asignado por la API |
| id_empleado | int | Sí (generado) | — | id de un empleado existente | Se toma de la ruta |
| fecha_inicio | date | Sí | — | formato ISO `AAAA-MM-DD` | Inicio del contrato |
| fecha_fin | date o null | No | `null` | ISO `AAAA-MM-DD`; si no es nula, >= `fecha_inicio` | Fin del contrato; `null` = sin fecha de fin |
| salario_anual | float | Sí | — | > 0 y finito | Salario bruto anual |
| tipo | enum `TipoContrato` | Sí | — | uno de los valores de 4.3 | Tipo de contrato |

### 4.1 Esquemas de la API

| Esquema | Uso | Campos |
|---------|-----|--------|
| `EmpleadoCrear` | Entrada de `POST /empleados` | nombre, email, cargo, activo (opcional) |
| `EmpleadoActualizar` | Entrada de `PUT /empleados/{id}` | nombre, email, cargo, activo (todos obligatorios) |
| `Empleado` | Salida | id, nombre, email, cargo, activo |
| `ContratoCrear` | Entrada de `POST /empleados/{id}/contratos` | fecha_inicio, fecha_fin (opcional), salario_anual, tipo |
| `Contrato` | Salida | id_contrato, id_empleado, fecha_inicio, fecha_fin, salario_anual, tipo |

Los modelos de entrada no llevan `id`, `id_contrato` ni `id_empleado`: los asigna la API, y el cliente
no puede fijarlos ni cambiarlos. Todos los modelos de entrada RECHAZAN campos desconocidos (422).

### 4.2 Formato de `empleados.json`

Objeto JSON con las claves `empleados` (lista de objetos con la forma de `Empleado`), `contratos`
(lista con la forma de `Contrato`), `siguiente_id_empleado` y `siguiente_id_contrato` (enteros >= 1).
Los contadores se guardan para que un id nunca se reutilice tras un reinicio. Las fechas se guardan
en ISO `AAAA-MM-DD`.

### 4.3 Enumerados

Valores en minúsculas y sin tildes, tal como se envían y se devuelven.

- `Cargo`: `desarrollador`, `analista`, `manager`, `soporte`.
- `TipoContrato`: `indefinido`, `temporal`, `practicas` (el PDF dice "prácticas"; se envía `practicas`).

## 5. Contrato de la API

Todos los errores de validación (cuerpo, ruta o query) devuelven `422` con el formato estándar de
FastAPI (`{"detail": [...]}`), incluidos cuerpo con JSON inválido y cuerpo que no es un objeto JSON.
Ninguna entrada inválida del cliente puede provocar un `500`; el 500 solo se admite por fallo interno inesperado (RN-16).

### Errores y mensajes

| Código | Situación | Cuerpo exacto |
|--------|-----------|---------------|
| 404 | Empleado inexistente (cualquier endpoint con `{id}`) | `{"detail": "Empleado no encontrado"}` |
| 409 | Email ya usado por otro empleado | `{"detail": "Ya existe un empleado con ese email"}` |
| 422 | Validación fallida | Formato estándar de FastAPI |
| 500 | Fallo interno inesperado (incluido un fallo al guardar el fichero) | `{"detail": "Error interno del servidor"}` (sin traza, rutas ni datos internos) |

### 5.1 `POST /empleados` — Alta de empleado

- **Entrada:** `EmpleadoCrear`.
- **Respuesta OK:** `201 Created` → `Empleado`.
- **Errores:** 422 (validación), 409 (email duplicado).

### 5.2 `GET /empleados` — Listado

- **Query opcional:** `cargo` (valor de `Cargo`), `activo` (booleano).
- **Respuesta OK:** `200` → lista de `Empleado` ordenada por `id` ascendente; `[]` si no hay ninguno. Sin filtros devuelve todos, activos e inactivos.
- **Errores:** 422 (`cargo` fuera del enum o `activo` no booleano).

### 5.3 `GET /empleados/{id}` — Detalle

- **Ruta:** `id` entero.
- **Respuesta OK:** `200` → `Empleado`.
- **Errores:** 404 (no existe, incluido `0` o negativo), 422 (`id` no entero).

### 5.4 `PUT /empleados/{id}` — Actualización

- **Entrada:** `EmpleadoActualizar` (sustitución completa de nombre, email, cargo y activo).
- **Respuesta OK:** `200` → `Empleado` actualizado, con el mismo `id`.
- **Errores:** 404, 409 (email de otro empleado), 422.

### 5.5 `DELETE /empleados/{id}` — Baja lógica

- **Respuesta OK:** `200` → `Empleado` con `activo=false`. No borra el empleado ni sus contratos.
- **Errores:** 404, 422 (`id` no entero).

### 5.6 `POST /empleados/{id}/contratos` — Registrar contrato

- **Entrada:** `ContratoCrear`.
- **Respuesta OK:** `201 Created` → `Contrato`.
- **Errores:** 404 (empleado inexistente), 422.

### 5.7 `GET /empleados/{id}/contratos` — Listar contratos del empleado

- **Query opcional:** `vencidos` (booleano).
- **Respuesta OK:** `200` → lista de `Contrato` del empleado, ordenada por `id_contrato` ascendente; `[]` si no tiene.
  - Sin `vencidos`: todos.
  - `vencidos=true`: solo los vencidos.
  - `vencidos=false`: solo los no vencidos.
- **Errores:** 404, 422 (`vencidos` no booleano o `id` no entero).

## 6. Reglas de negocio

- **RN-01 (ids):** los ids de empleado y de contrato los asigna la API, son enteros secuenciales desde 1 y nunca se reutilizan. Los contratos comparten un único contador global.
- **RN-02 (baja lógica):** `DELETE` solo pone `activo=false`; es idempotente.
- **RN-03 (PUT):** sustituye los cuatro campos editables; puede reactivar (`activo=true`). No puede cambiar el `id`.
- **RN-04 (email único):** el email es único sin distinguir mayúsculas. En `PUT`, reenviar el propio email no es conflicto.
- **RN-05 (nombre):** se recortan los espacios laterales antes de validar y guardar; solo espacios es inválido.
- **RN-06 (filtros de empleados):** `cargo` y `activo` se combinan con AND.
- **RN-07 (contrato vencido):** un contrato está vencido si `fecha_fin` no es nula y es estrictamente anterior a la fecha actual del servidor. Con `fecha_fin` nula o igual a hoy NO está vencido.
- **RN-08 (fechas):** `fecha_fin` >= `fecha_inicio` (iguales permitido).
- **RN-09 (contratos y estado):** se puede registrar un contrato a un empleado inactivo, y los contratos de un mismo empleado pueden solaparse.
- **RN-10 (persistencia):** al iniciar se carga `empleados.json` una sola vez; si no existe, se arranca sin datos (el fichero se crea en la primera escritura). Tras cada operación de escritura con éxito se guarda el fichero. Las lecturas y las peticiones rechazadas (404, 409, 422) no lo leen ni lo escriben.
- **RN-11 (rendimiento):** el acceso a un empleado por id DEBE ser O(1) (índice por id en memoria) y no releer el fichero en cada petición.
- **RN-12 (escritura atómica):** el guardado escribe en un fichero temporal del mismo directorio y lo sustituye con `os.replace`; nunca queda un fichero a medias ni temporales residuales (si el guardado falla, el temporal se elimina). El guardado DEBE hacerse desde `app/storage.py` con `import os` y la llamada `os.replace(temporal, ruta)` a través del módulo `os` (no `from os import replace`), para que los tests puedan sustituirla (sección 8).
- **RN-13 (concurrencia):** las operaciones de escritura (comprobar, asignar id, modificar y guardar) se ejecutan bajo un bloqueo, de modo que escrituras simultáneas no generan ids duplicados ni pierden datos.
- **RN-14 (ruta del fichero):** la ruta es configurable (variable de entorno `EMPLEADOS_JSON`, por defecto `empleados.json` en el directorio de trabajo) y reconfigurable por código para los tests.
- **RN-15 (fichero corrupto):** si `empleados.json` existe pero no es un JSON válido con el formato de 4.2, la carga falla con error explícito y NO sobrescribe el fichero.
- **RN-16 (errores seguros):** los errores no exponen trazas, rutas del sistema ni datos internos; cualquier excepción no controlada (incluida la que ocurra durante el guardado del JSON, por ejemplo un `OSError` en `os.replace`) devuelve el 500 de la tabla de errores, `{"detail": "Error interno del servidor"}`. El detalle de la excepción (tipo, mensaje, traza) se registra solo en el log del servidor.
- **RN-17 (fallo de guardado, suposicion):** si el guardado falla, la operación de escritura NO se aplica: los datos en memoria (empleados, contratos y contadores de ids) vuelven al estado previo a la petición, de modo que memoria y fichero no divergen. El fichero conserva su contenido anterior. Verificado por CA-75.

## 7. Criterios de aceptación

Fechas de ejemplo: `2024-01-01`, `2024-12-31`. "Hoy" es la fecha del servidor. Email de ejemplo en dominio `empresa.com`.

### Alta de empleado

| ID | Endpoint / Regla | Dado | Cuando | Entonces |
|----|------------------|------|--------|----------|
| CA-01 | POST /empleados | sin empleados | envío `{"nombre":"Ana Ruiz","email":"ana@empresa.com","cargo":"desarrollador"}` | 201 y cuerpo `{"id":1,"nombre":"Ana Ruiz","email":"ana@empresa.com","cargo":"desarrollador","activo":true}` |
| CA-02 | POST /empleados | — | envío el alta con `"activo": false` | 201 y `activo=false` |
| CA-03 | POST /empleados | — | envío `"email":"no-es-un-email"` | 422 |
| CA-04 | POST /empleados | — | envío `"cargo":"director"` | 422 |
| CA-05 | POST /empleados | — | envío `"nombre":"A"` | 422 |
| CA-06 | POST /empleados | — | envío `nombre` de 101 caracteres | 422 |
| CA-07 | POST /empleados | — | envío `nombre` de 2 caracteres (`"Al"`) | 201 |
| CA-08 | POST /empleados | — | envío el alta sin `cargo` | 422 |
| CA-09 | POST /empleados | — | envío el alta con el campo extra `"id": 5` | 422 |
| CA-10 | POST /empleados | — | envío un cuerpo con JSON inválido (`{"nombre":`) | 422 (nunca 500) |
| CA-11 | POST /empleados | — | envío un cuerpo que es una lista JSON (`[]`) | 422 (nunca 500) |
| CA-12 | POST /empleados · RN-04 | existe un empleado con email `ana@empresa.com` | envío otro con email `ANA@empresa.com` | 409 con `{"detail":"Ya existe un empleado con ese email"}` |
| CA-13 | POST /empleados · RN-01 | existe el empleado con id 1 | doy de alta otro con email distinto | 201 con `id=2` |
| CA-14 | POST /empleados · RN-05 | — | envío `"nombre":"   "` | 422 |
| CA-15 | POST /empleados · RN-05 | — | envío `"nombre":"  Ana Ruiz  "` | 201 con `nombre="Ana Ruiz"` |

### Listado y detalle

| ID | Endpoint / Regla | Dado | Cuando | Entonces |
|----|------------------|------|--------|----------|
| CA-16 | GET /empleados | sin empleados | pido `GET /empleados` | 200 y `[]` |
| CA-17 | GET /empleados | existen 3 empleados (ids 1, 2, 3), uno de ellos inactivo | pido `GET /empleados` | 200 con los 3, orden de id 1, 2, 3 |
| CA-18 | GET /empleados | existen un `desarrollador` y dos `analista` | pido `GET /empleados?cargo=analista` | 200 con solo los dos analistas |
| CA-19 | GET /empleados | existen un empleado activo y uno inactivo | pido `GET /empleados?activo=false` | 200 con solo el inactivo |
| CA-20 | GET /empleados · RN-06 | existen analista activo, analista inactivo y desarrollador activo | pido `GET /empleados?cargo=analista&activo=true` | 200 con solo el analista activo |
| CA-21 | GET /empleados | — | pido `GET /empleados?cargo=director` | 422 |
| CA-22 | GET /empleados | — | pido `GET /empleados?activo=quizas` | 422 |
| CA-23 | GET /empleados/{id} | existe el empleado 1 | pido `GET /empleados/1` | 200 con los campos de ese empleado |
| CA-24 | GET /empleados/{id} | no existe el empleado 99 | pido `GET /empleados/99` | 404 con `{"detail":"Empleado no encontrado"}` |
| CA-25 | GET /empleados/{id} | — | pido `GET /empleados/abc` | 422 |
| CA-26 | GET /empleados/{id} | — | pido `GET /empleados/0` | 404 con `{"detail":"Empleado no encontrado"}` |

### Actualización y baja

| ID | Endpoint / Regla | Dado | Cuando | Entonces |
|----|------------------|------|--------|----------|
| CA-27 | PUT /empleados/{id} | existe el empleado 1 | envío `PUT /empleados/1` con `{"nombre":"Ana Gil","email":"ana.gil@empresa.com","cargo":"manager","activo":true}` | 200, `id=1` y los campos nuevos; un `GET /empleados/1` posterior los devuelve |
| CA-28 | PUT /empleados/{id} | no existe el empleado 99 | envío un `PUT /empleados/99` válido | 404 con `{"detail":"Empleado no encontrado"}` |
| CA-29 | PUT /empleados/{id} | existe el empleado 1 | envío `PUT /empleados/1` con `"email":"malo"` | 422 y el empleado 1 no cambia |
| CA-30 | PUT /empleados/{id} · RN-04 | existen el empleado 1 (`ana@empresa.com`) y el 2 (`luis@empresa.com`) | envío `PUT /empleados/2` con `"email":"ana@empresa.com"` | 409 con `{"detail":"Ya existe un empleado con ese email"}` |
| CA-31 | PUT /empleados/{id} · RN-04 | existe el empleado 1 (`ana@empresa.com`) | envío `PUT /empleados/1` con el mismo email y otro nombre | 200 |
| CA-32 | PUT /empleados/{id} | existe el empleado 1 | envío `PUT /empleados/1` con el campo extra `"id": 7` | 422 |
| CA-33 | PUT /empleados/{id} · RN-03 | existe el empleado 1 con `activo=false` | envío `PUT /empleados/1` con `"activo": true` y el resto válido | 200 con `activo=true` |
| CA-34 | DELETE /empleados/{id} · RN-02 | existe el empleado 1 activo | envío `DELETE /empleados/1` | 200 con `activo=false`; `GET /empleados/1` sigue devolviéndolo con `activo=false` |
| CA-35 | DELETE /empleados/{id} | no existe el empleado 99 | envío `DELETE /empleados/99` | 404 con `{"detail":"Empleado no encontrado"}` |
| CA-36 | DELETE /empleados/{id} · RN-02 | el empleado 1 ya está inactivo | envío `DELETE /empleados/1` | 200 con `activo=false` |
| CA-37 | DELETE /empleados/{id} · RN-02 | el empleado 1 tiene 1 contrato | envío `DELETE /empleados/1` y pido `GET /empleados/1/contratos` | el segundo devuelve 200 con ese contrato |

### Contratos

| ID | Endpoint / Regla | Dado | Cuando | Entonces |
|----|------------------|------|--------|----------|
| CA-38 | POST /empleados/{id}/contratos | existe el empleado 1 | envío `{"fecha_inicio":"2024-01-01","fecha_fin":"2024-12-31","salario_anual":30000.0,"tipo":"temporal"}` | 201 y cuerpo `{"id_contrato":1,"id_empleado":1,"fecha_inicio":"2024-01-01","fecha_fin":"2024-12-31","salario_anual":30000.0,"tipo":"temporal"}` |
| CA-39 | POST /empleados/{id}/contratos | existe el empleado 1 | envío un contrato `indefinido` sin `fecha_fin` | 201 con `fecha_fin=null` |
| CA-40 | POST /empleados/{id}/contratos | no existe el empleado 99 | envío un contrato válido a `/empleados/99/contratos` | 404 con `{"detail":"Empleado no encontrado"}` |
| CA-41 | POST /empleados/{id}/contratos | existe el empleado 1 | envío `"salario_anual": 0` | 422 |
| CA-42 | POST /empleados/{id}/contratos | existe el empleado 1 | envío `"salario_anual": -100` | 422 |
| CA-43 | POST /empleados/{id}/contratos · RN-08 | existe el empleado 1 | envío `fecha_inicio` `2024-06-01` y `fecha_fin` `2024-05-31` | 422 |
| CA-44 | POST /empleados/{id}/contratos · RN-08 | existe el empleado 1 | envío `fecha_inicio` y `fecha_fin` ambas `2024-06-01` | 201 |
| CA-45 | POST /empleados/{id}/contratos | existe el empleado 1 | envío `"tipo":"becario"` | 422 |
| CA-46 | POST /empleados/{id}/contratos | existe el empleado 1 | envío `"fecha_inicio":"01/01/2024"` | 422 |
| CA-47 | POST /empleados/{id}/contratos | existe el empleado 1 | envío un contrato válido con el campo extra `"id_empleado": 2` | 422 |
| CA-48 | POST /empleados/{id}/contratos | existe el empleado 1 | envío un contrato sin `fecha_inicio` | 422 |
| CA-49 | POST /empleados/{id}/contratos · RN-09 (suposicion) | el empleado 1 está inactivo | envío un contrato válido | 201 |
| CA-50 | POST /empleados/{id}/contratos · RN-09 (suposicion) | el empleado 1 tiene un contrato de `2024-01-01` a `2024-12-31` | envío otro de `2024-06-01` a `2025-06-01` | 201 |
| CA-51 | POST /empleados/{id}/contratos · RN-01 | existen los empleados 1 y 2, y el 1 tiene el contrato 1 | registro un contrato al empleado 2 | 201 con `id_contrato=2` e `id_empleado=2` |

### Listado de contratos

| ID | Endpoint / Regla | Dado | Cuando | Entonces |
|----|------------------|------|--------|----------|
| CA-52 | GET /empleados/{id}/contratos | el empleado 1 tiene los contratos 1 y 3, y el empleado 2 el 2 | pido `GET /empleados/1/contratos` | 200 con solo los contratos 1 y 3, en ese orden |
| CA-53 | GET /empleados/{id}/contratos | existe el empleado 1 sin contratos | pido `GET /empleados/1/contratos` | 200 y `[]` |
| CA-54 | GET /empleados/{id}/contratos | no existe el empleado 99 | pido `GET /empleados/99/contratos` | 404 con `{"detail":"Empleado no encontrado"}` |
| CA-55 | GET /empleados/{id}/contratos · RN-07 | el empleado 1 tiene un contrato con `fecha_fin` `2020-12-31` y otro con `fecha_fin` en 10 años | pido `?vencidos=true` | 200 con solo el de 2020 |
| CA-56 | GET /empleados/{id}/contratos · RN-07 (suposicion) | mismos contratos que CA-55 | pido `?vencidos=false` | 200 con solo el de dentro de 10 años |
| CA-57 | GET /empleados/{id}/contratos · RN-07 | el empleado 1 tiene un contrato con `fecha_fin` nula | pido `?vencidos=true` | 200 y `[]` |
| CA-58 | GET /empleados/{id}/contratos · RN-07 (suposicion) | el empleado 1 tiene un contrato con `fecha_fin` igual a hoy | pido `?vencidos=true` | 200 y `[]` |
| CA-59 | GET /empleados/{id}/contratos | existe el empleado 1 | pido `?vencidos=quizas` | 422 |

### Persistencia, rendimiento y robustez

| ID | Endpoint / Regla | Dado | Cuando | Entonces |
|----|------------------|------|--------|----------|
| CA-60 | RN-10 | fichero temporal configurado y vacío | hago un `POST /empleados` válido | el fichero contiene JSON con ese empleado en `empleados` |
| CA-61 | RN-10 | existe el empleado 1 | hago un `PUT /empleados/1` válido | el fichero refleja los datos nuevos |
| CA-62 | RN-10 | existe el empleado 1 activo | hago `DELETE /empleados/1` | el fichero contiene al empleado 1 con `activo=false` |
| CA-63 | RN-10 | existe el empleado 1 | registro un contrato válido | el fichero contiene el contrato en `contratos` |
| CA-64 | RN-10 | hay 1 empleado y 1 contrato | se descartan los datos cargados y se recarga desde el fichero | `GET /empleados/1` y `GET /empleados/1/contratos` devuelven los mismos datos |
| CA-65 | RN-01 · RN-10 | hay empleado 1 y contrato 1, y se recarga desde el fichero | doy de alta un empleado y un contrato | ids 2 y 2 respectivamente (sin reutilizar) |
| CA-66 | RN-10 | el fichero configurado no existe | se recarga y pido `GET /empleados` | 200 y `[]` |
| CA-67 | RN-15 (suposicion) | el fichero contiene `{{no json` | se intenta recargar | la recarga falla con excepción y el contenido del fichero no cambia |
| CA-68 | RN-10 · RN-11 | hay un empleado cargado | edito el fichero externamente y pido `GET /empleados` y `GET /empleados/1` | las respuestas siguen reflejando los datos cargados al iniciar (no se relee el fichero) y el fichero no se reescribe |
| CA-69 | RN-10 | hay un empleado guardado | hago peticiones rechazadas (422, 404 y 409) | el contenido y la fecha de modificación del fichero no cambian |
| CA-70 | RN-12 | fichero temporal configurado | hago un `POST /empleados` válido | el directorio solo contiene `empleados.json` (sin temporales) y el fichero es JSON válido |
| CA-71 | RN-13 | sin empleados | lanzo 20 `POST /empleados` simultáneos desde hilos, con emails distintos | los 20 devuelven 201, ids únicos 1..20 y el fichero contiene los 20 |
| CA-72 | RN-14 | se configura una ruta temporal distinta | hago un `POST /empleados` válido | se escribe en esa ruta y no en `empleados.json` del directorio de trabajo |
| CA-73 | Contrato de tests | hay datos y contadores avanzados | llamo a `app.storage.reset()` | `GET /empleados` devuelve `[]` y el siguiente alta recibe `id=1` |
| CA-74 | RN-16 · RN-12 | `os.replace` está sustituida (con `monkeypatch.setattr(os, "replace", ...)`) por una función que lanza `OSError("disco lleno")` y el cliente es `TestClient(app, raise_server_exceptions=False)` | hago un `POST /empleados` válido | 500 con cuerpo exacto `{"detail":"Error interno del servidor"}`, sin traza, rutas ni el texto de la excepción (`disco lleno`) en el cuerpo |
| CA-75 | RN-17 · RN-16 (suposicion) | fichero temporal configurado y sin empleados (tras `reset()`), `os.replace` sustituida (con `monkeypatch.setattr(os, "replace", ...)`) por una función que lanza `OSError("disco lleno")` y el cliente es `TestClient(app, raise_server_exceptions=False)` | hago un `POST /empleados` válido con `{"nombre":"Ana Ruiz","email":"ana@empresa.com","cargo":"desarrollador"}`; restauro `os.replace` (`monkeypatch.undo()`) y pido `GET /empleados`; hago de nuevo el mismo `POST /empleados` válido | el primer `POST` responde 500 con `{"detail":"Error interno del servidor"}`; el `GET /empleados` devuelve 200 y `[]`; el segundo `POST` devuelve 201 con `id=1` (y el mismo email no da 409); tras el primer `POST` el fichero JSON no contiene al empleado (`empleados` vacío) |

## 8. Contrato para los tests

- La app se importa con `from app.main import app`; el cliente es `TestClient(app)`.
- `app.storage.configurar(ruta)`: fija la ruta del fichero JSON (ruta a un fichero temporal en los tests) y carga su contenido.
- `app.storage.reset()`: deja la aplicación sin datos (sin empleados ni contratos), reinicia ambos contadores a 1 y persiste ese estado vacío en la ruta configurada.
- `app.storage.recargar()`: descarta los datos cargados y vuelve a cargar el contenido de la ruta configurada (fichero inexistente = sin datos; fichero corrupto = excepción, RN-15).
- Punto de fallo del guardado (CA-74 y CA-75): `app/storage.py` DEBE hacer `import os` y guardar con la llamada `os.replace(temporal, ruta)` a través del módulo `os` (no `from os import replace`). Así el test provoca el fallo con `monkeypatch.setattr(os, "replace", funcion_que_lanza)`, donde la función lanza `OSError` (p. ej. `OSError("disco lleno")`). Cualquier excepción no controlada durante el guardado se traduce en el 500 `{"detail": "Error interno del servidor"}` (RN-16), con el detalle solo en el log.
- Para que el 500 llegue como respuesta y no se relance en el test, los tests de CA-74 y CA-75 DEBEN crear el cliente con `TestClient(app, raise_server_exceptions=False)`.
- Tras el fallo, el estado en memoria vuelve al previo a la petición (RN-17, suposicion; verificado por CA-75). `monkeypatch` restaura `os.replace` al terminar el test; en CA-75 se restaura además a mitad del test con `monkeypatch.undo()` para comprobar el estado posterior al fallo. Para comprobar el contenido del fichero, el test lo lee directamente de la ruta temporal configurada.
- Los tests NO deben tocar el `empleados.json` real: configuran una ruta temporal antes de cada test.
- Los emails de los tests usan dominios reales de ejemplo como `empresa.com`, para evitar el rechazo de dominios reservados por `email-validator`.

## 9. Dudas abiertas y suposiciones

| Duda | Pregunta al cliente | Suposición adoptada |
|------|---------------------|---------------------|
| Tipo de id | ¿`id` entero o UUID? | Entero secuencial desde 1 (el id de contrato es otro contador global). |
| Semántica de "vencidos" | ¿Vencido es `fecha_fin` anterior a hoy? ¿Y `vencidos=false`? | RN-07: `fecha_fin` no nula y anterior a hoy; `false` devuelve el resto. CA-56 y CA-58 `(suposicion)`. |
| `fecha_fin` opcional | ¿Puede un contrato no tener fecha de fin? | Sí, cualquier tipo puede dejarla nula; sin validar `tipo` contra `fecha_fin`. |
| Comportamiento de PUT | ¿Sustitución completa o parcial? ¿Puede reactivar? | Sustitución completa de los cuatro campos; puede reactivar. |
| Respuesta de DELETE | ¿204 o devuelve el empleado? | 200 con el empleado (`activo=false`); idempotente. |
| Contratos de empleado inactivo | ¿Se permiten? | Sí. CA-49 `(suposicion)`. |
| Solapamiento de contratos | ¿Se prohíbe? | No se valida. CA-50 `(suposicion)`. |
| Email único | ¿Debe ser único? | Sí, sin distinguir mayúsculas, con 409. |
| `activo` en el alta | ¿Obligatorio? | Opcional, por defecto `true`. |
| Fichero corrupto | ¿Qué hacer al iniciar? | Fallar con error explícito sin sobrescribir. CA-67 `(suposicion)`. |
| Concurrencia | ¿Varios procesos? | Solo hilos de un proceso (fuera de alcance varios procesos). |
| Estado tras fallo de guardado | Si falla el guardado en disco, ¿debe la operación quedar sin efecto? | RN-17: sí; se revierten datos y contadores en memoria para que memoria y fichero no diverjan. Decisión de arquitectura, no pedida por el cliente. CA-75 `(suposicion)`. |

## 10. Historial de cambios

| Versión | Fecha | Cambio | CA afectados |
|---------|-------|--------|--------------|
| 1.0 | 2026-12-03 | Versión inicial para el dominio empleados y contratos (sustituye la spec del inventario) | CA-01…CA-74 |
| 1.1 | 2026-12-04 | Fija el punto de fallo del guardado (`import os` + `os.replace(temporal, ruta)`), 500 genérico ante cualquier excepción de guardado, RN-17 (revertir memoria, suposicion) y `raise_server_exceptions=False` en el contrato de tests. Vocabulario: "almacén" sustituido por "sin empleados" / "datos cargados" / "almacenamiento" | CA-01, CA-16, CA-64, CA-68, CA-71 (solo redacción); CA-74 (precisa el mecanismo) |
| 1.2 | 2026-12-04 | Nuevo CA-75 que verifica RN-17 (estado y fichero tras fallo de guardado). La excepción simulada en CA-74, RN-16 y sección 8 pasa a ser explícitamente `OSError`. Sección 8: `monkeypatch.undo()` y lectura del fichero en CA-75. Sección 9: la duda del fallo de guardado ya tiene CA propio | CA-74 (precisa `OSError`); CA-75 (nuevo) |
| 1.3 | 2026-12-04 | Aclaraciones de redacción: el 500 solo por fallo interno inesperado (sección 5) y papel de la memoria como copia de trabajo (sección 3) | Ninguno (solo redacción) |
