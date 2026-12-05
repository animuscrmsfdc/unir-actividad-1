# SPEC — API de empleados y contratos laborales

**Versión:** 1.4.4
**Estado:** Aprobada
**Última actualización:** 2026-12-05

## 1. Objetivo

Ofrecer una API REST que administre el directorio de empleados de una empresa y los contratos
laborales asociados a cada uno. La información DEBE conservarse entre reinicios en el fichero
`empleados.json`. La baja de un empleado es lógica: nunca se borra información.

## 2. Alcance

### Incluido

- Alta, listado (con filtros), detalle, actualización y baja lógica de empleados.
- Registro y listado de contratos de un empleado, con filtro de contratos vencidos.
- Persistencia en `empleados.json` (carga y validación al arrancar la aplicación, guardado tras cada escritura).
- Validaciones estrictas, validación del fichero al cargarlo, escritura atómica y duradera del fichero y exclusión mutua en las escrituras.

### Fuera de alcance

- Autenticación, autorización y roles.
- Base de datos distinta de `empleados.json`.
- Endpoints no listados en la sección 5 (por ejemplo editar o borrar un contrato, o borrado físico de empleados).
- Paginación, ordenación configurable y búsqueda por texto.
- Validación de solapamiento entre contratos de un mismo empleado.
- Acceso concurrente de varios procesos al mismo fichero (solo se protege la concurrencia entre hilos de un proceso).
- Índice de contratos por empleado y optimización de la copia de datos en escrituras rechazadas.
- Sincronizar (`fsync`) el directorio que contiene el fichero tras `os.replace`.
- Reparación o migración automática de un `empleados.json` inválido.

## 3. Stack

- Python 3.13 o 3.14.
- FastAPI, Pydantic v2 (con `email-validator`), uvicorn.
- Persistencia: `empleados.json` (carga única al arrancar la aplicación, nunca al importar los módulos; guardado tras cada cambio). La memoria es la copia de trabajo cargada del fichero: sirve las lecturas y recibe las escrituras. `empleados.json` es la fuente persistente y, si el guardado falla, la memoria se revierte (RN-17).
- Tests: pytest + TestClient (httpx). Tipos: mypy.

## 4. Modelo de datos

### Empleado

| Campo | Tipo | Obligatorio | Por defecto | Restricciones | Descripción |
|-------|------|-------------|-------------|---------------|-------------|
| id | int | Sí (generado) | — | >= 1, único, secuencial desde 1, nunca se reutiliza | Identificador asignado por la API |
| nombre | str | Sí | — | tras recortar espacios laterales: 2 a 100 caracteres | Nombre del empleado |
| email | str | Sí | — | tras recortar espacios laterales: email válido; único sin distinguir mayúsculas | Correo electrónico |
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
en ISO `AAAA-MM-DD`. Al cargarlo, el fichero se valida con las reglas de RN-18.

### 4.3 Enumerados

Valores en minúsculas y sin tildes, tal como se envían y se devuelven.

- `Cargo`: `desarrollador`, `analista`, `manager`, `soporte`.
- `TipoContrato`: `indefinido`, `temporal`, `practicas` (el PDF dice "prácticas"; se envía `practicas`). Decisión firme del humano: `practicas` es el único valor aceptado para ese tipo; la variante con tilde (`prácticas`) no se normaliza y se rechaza con 422 (CA-128).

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
- **RN-04 (email único):** el email (ya recortado, RN-05) es único sin distinguir mayúsculas. En `PUT`, reenviar el propio email no es conflicto.
- **RN-05 (nombre y email):** en `nombre` y `email` se recortan los espacios laterales antes de validar, de comprobar la unicidad del email (RN-04) y de guardar; un valor de solo espacios, o un `email` con formato inválido tras el recorte, es inválido (422). El email se devuelve y se guarda recortado.
- **RN-06 (filtros de empleados):** `cargo` y `activo` se combinan con AND.
- **RN-07 (contrato vencido):** un contrato está vencido si `fecha_fin` no es nula y es estrictamente anterior a la fecha actual del servidor. Con `fecha_fin` nula o igual a hoy NO está vencido.
- **RN-08 (fechas):** `fecha_fin` >= `fecha_inicio` (iguales permitido).
- **RN-09 (contratos y estado):** se puede registrar un contrato a un empleado inactivo, y los contratos de un mismo empleado pueden solaparse.
- **RN-10 (persistencia):** al arrancar la aplicación (RN-20) se carga `empleados.json` una sola vez; si no existe, se arranca sin datos (el fichero se crea en la primera escritura). Tras cada operación de escritura con éxito se guarda el fichero. Las lecturas y las peticiones rechazadas (404, 409, 422) no lo leen ni lo escriben.
- **RN-11 (rendimiento):** el acceso a un empleado por id DEBE ser O(1) (índice por id en memoria) y no releer el fichero en cada petición.
- **RN-12 (escritura atómica y duradera):** el guardado escribe en un fichero temporal del mismo directorio, vuelca el contenido (`flush`) y lo fuerza a disco con `os.fsync` sobre el descriptor del temporal ANTES de sustituir el fichero con `os.replace`; nunca queda un fichero a medias ni temporales residuales (si el guardado falla, incluido un fallo de `os.fsync`, el temporal se elimina). El guardado DEBE hacerse desde `app/storage.py` con `import os` y las llamadas `os.fsync(descriptor)` y `os.replace(temporal, ruta)` a través del módulo `os` (no `from os import replace, fsync`), para que los tests puedan sustituirlas (sección 8). Un fallo de `os.fsync` es un fallo de guardado a todos los efectos (RN-16 y RN-17).
- **RN-13 (concurrencia):** las operaciones de escritura (comprobar, asignar id, modificar y guardar) se ejecutan bajo un bloqueo, de modo que escrituras simultáneas no generan ids duplicados ni pierden datos.
- **RN-14 (ruta del fichero):** la ruta es configurable (variable de entorno `EMPLEADOS_JSON`, por defecto `empleados.json` en el directorio de trabajo) y reconfigurable por código para los tests.
- **RN-15 (fichero corrupto):** si `empleados.json` existe pero no es un JSON válido con el formato de 4.2 y las reglas de RN-18, la carga falla con la excepción `app.storage.ErrorDatos` y NO sobrescribe el fichero. Un fichero vacío (0 bytes) o ilegible también es inválido.
- **RN-16 (errores seguros):** los errores no exponen trazas, rutas del sistema ni datos internos; cualquier excepción no controlada (incluida la que ocurra durante el guardado del JSON, por ejemplo un `OSError` en `os.replace` o en `os.fsync`) devuelve el 500 de la tabla de errores, `{"detail": "Error interno del servidor"}`. El detalle de la excepción (tipo, mensaje, traza) se registra solo en el log del servidor (RN-21).
- **RN-17 (fallo de guardado, suposicion):** si el guardado falla, la operación de escritura NO se aplica: los datos en memoria (empleados, contratos y contadores de ids) vuelven al estado previo a la petición, de modo que memoria y fichero no divergen. El fichero conserva su contenido anterior. Verificado por CA-75 (fallo de `os.replace`) y CA-106 (fallo de `os.fsync`).
- **RN-18 (validación de la carga):** al cargar `empleados.json` (arranque, `configurar`, `recargar`) se valida TODO el contenido; cualquier incumplimiento lanza `app.storage.ErrorDatos` y el fichero no se modifica. Reglas:
  - La raíz es un objeto JSON con las cuatro claves de 4.2 (`empleados`, `contratos`, `siguiente_id_empleado`, `siguiente_id_contrato`) y ninguna otra (suposicion).
  - `empleados` y `contratos` son listas de objetos con exactamente los campos de `Empleado` y `Contrato` (todos presentes, ninguno desconocido) y las mismas restricciones que los modelos de la API (4, 4.3, RN-05, RN-08).
  - Recorte de espacios: el `nombre` y el `email` de cada empleado del fichero reciben el mismo tratamiento que en la API (RN-05). Se recortan los espacios laterales ANTES de comprobar la longitud del `nombre` (2-100 caracteres), el formato del `email` y la unicidad del `email` (sin distinguir mayúsculas). Un `nombre` con menos de 2 caracteres tras el recorte (por ejemplo `"   "` o `" A "`), o un `email` de solo espacios o con formato inválido tras el recorte, lanza `ErrorDatos`. Si el valor es válido, se ACEPTA y se almacena en memoria ya recortado (no se rechaza por tener espacios laterales); el fichero no se reescribe en la carga, solo en la siguiente escritura con éxito. Dos emails que solo difieren en espacios laterales (o en mayúsculas) son duplicados. Los demás campos con restricción (enumerados, fechas) se validan tal cual, sin recorte.
  - Tipos estrictos, sin conversión: un entero no puede ser texto (`"1"`) ni booleano; `activo` solo `true` o `false` (no `1`/`0`); `salario_anual` es un número JSON (no texto, no booleano, no `NaN` ni infinito); las fechas son texto ISO `AAAA-MM-DD`; los enums, uno de los valores exactos de 4.3.
  - `id` de empleado único; `id_contrato` único; `email` único sin distinguir mayúsculas.
  - Todo `id_empleado` de un contrato es el `id` de un empleado de la lista.
  - `siguiente_id_empleado` es entero >= 1 y mayor que el `id` máximo de `empleados`; `siguiente_id_contrato` es entero >= 1 y mayor que el `id_contrato` máximo de `contratos`. Los ids pueden tener huecos.
- **RN-19 (recarga y configuración atómicas):** `recargar()` y `configurar(ruta)` o cargan y validan el fichero completo y entonces sustituyen datos (y ruta, en `configurar`), o fallan sin cambiar nada: si lanzan `ErrorDatos`, se conservan la ruta y los datos anteriores en memoria. `configurar` con una ruta inexistente es válido y deja la aplicación sin datos (RN-10).
- **RN-20 (carga en el arranque):** importar `app.storage` o `app.main` NO lee ni valida `empleados.json`, aunque esté corrupto. La carga ocurre al arrancar la aplicación (evento de arranque/lifespan de FastAPI) sobre la ruta vigente en ese momento (RN-14). Si el fichero es inválido, el arranque falla con `ErrorDatos` y la aplicación no sirve peticiones. Un `TestClient` que no se usa como gestor de contexto no ejecuta el arranque; los datos de los tests se cargan con `configurar`/`recargar`.
- **RN-21 (log del 500, suposicion):** por cada 500 se emite un registro de log de nivel `ERROR` que contiene el texto `id_error=` seguido de un identificador único de 32 caracteres hexadecimales (uuid4 sin guiones), el tipo y mensaje de la excepción y su traza. Ese identificador NO se devuelve al cliente (ni en el cuerpo ni en las cabeceras). Dos 500 distintos usan identificadores distintos.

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
| CA-128 | POST /empleados/{id}/contratos · 4.3 | existen el empleado 1 y el contrato 1 de ese empleado | envío `POST /empleados/1/contratos` con `"tipo":"prácticas"` (con tilde) y el resto válido | 422 y no se crea ningún contrato (el empleado 1 sigue con un solo contrato) |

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
| CA-67 | RN-15 (suposicion) | el fichero contiene `{{no json` | se intenta recargar | la recarga lanza `app.storage.ErrorDatos` y el contenido del fichero no cambia |
| CA-68 | RN-10 · RN-11 | hay un empleado cargado | edito el fichero externamente y pido `GET /empleados` y `GET /empleados/1` | las respuestas siguen reflejando los datos cargados al iniciar (no se relee el fichero) y el fichero no se reescribe |
| CA-69 | RN-10 | hay un empleado guardado | hago peticiones rechazadas (422, 404 y 409) | el contenido y la fecha de modificación del fichero no cambian |
| CA-70 | RN-12 | fichero temporal configurado | hago un `POST /empleados` válido | el directorio solo contiene `empleados.json` (sin temporales) y el fichero es JSON válido |
| CA-71 | RN-13 | sin empleados | lanzo 20 `POST /empleados` simultáneos desde hilos, con emails distintos | los 20 devuelven 201, ids únicos 1..20 y el fichero contiene los 20 |
| CA-72 | RN-14 | se configura una ruta temporal distinta | hago un `POST /empleados` válido | se escribe en esa ruta y no en `empleados.json` del directorio de trabajo |
| CA-73 | Contrato de tests | hay datos y contadores avanzados | llamo a `app.storage.reset()` | `GET /empleados` devuelve `[]` y el siguiente alta recibe `id=1` |
| CA-74 | RN-16 · RN-12 | `os.replace` está sustituida (con `monkeypatch.setattr(os, "replace", ...)`) por una función que lanza `OSError("disco lleno")` y el cliente es `TestClient(app, raise_server_exceptions=False)` | hago un `POST /empleados` válido | 500 con cuerpo exacto `{"detail":"Error interno del servidor"}`, sin traza, rutas ni el texto de la excepción (`disco lleno`) en el cuerpo |
| CA-75 | RN-17 · RN-16 (suposicion) | fichero temporal configurado y sin empleados (tras `reset()`), `os.replace` sustituida (con `monkeypatch.setattr(os, "replace", ...)`) por una función que lanza `OSError("disco lleno")` y el cliente es `TestClient(app, raise_server_exceptions=False)` | hago un `POST /empleados` válido con `{"nombre":"Ana Ruiz","email":"ana@empresa.com","cargo":"desarrollador"}`; restauro `os.replace` (`monkeypatch.undo()`) y pido `GET /empleados`; hago de nuevo el mismo `POST /empleados` válido | el primer `POST` responde 500 con `{"detail":"Error interno del servidor"}`; el `GET /empleados` devuelve 200 y `[]`; el segundo `POST` devuelve 201 con `id=1` (y el mismo email no da 409); tras el primer `POST` el fichero JSON no contiene al empleado (`empleados` vacío) |

### Carga validada del fichero (RN-18, RN-19)

Fichero base **B** (válido): `{"empleados":[{"id":1,"nombre":"Ana Ruiz","email":"ana@empresa.com","cargo":"desarrollador","activo":true}],"contratos":[{"id_contrato":1,"id_empleado":1,"fecha_inicio":"2024-01-01","fecha_fin":"2024-12-31","salario_anual":30000.0,"tipo":"temporal"}],"siguiente_id_empleado":2,"siguiente_id_contrato":2}`. En los CA-77 a CA-99 la ruta configurada contiene B con SOLO el cambio indicado, y "carga" es llamar a `app.storage.recargar()`; en todos ellos `ErrorDatos` es `app.storage.ErrorDatos` y el contenido del fichero no cambia.

| ID | Endpoint / Regla | Dado | Cuando | Entonces |
|----|------------------|------|--------|----------|
| CA-76 | RN-18 | fichero con empleados ids 1 y 3, un contrato con `id_empleado=3`, `siguiente_id_empleado=4` y `siguiente_id_contrato=2` | cargo y pido `GET /empleados/3`, `GET /empleados/3/contratos` y doy de alta un empleado | la carga no falla, las lecturas devuelven los datos del fichero (200) y el alta recibe `id=4` |
| CA-77 | RN-18 | el fichero contiene `[]` | cargo | lanza `ErrorDatos` |
| CA-78 | RN-18 | B sin la clave `contratos` | cargo | lanza `ErrorDatos` |
| CA-79 | RN-18 (suposicion) | B con una clave extra `"version": 1` en la raíz | cargo | lanza `ErrorDatos` |
| CA-80 | RN-18 | B con `"id": "1"` (texto) en el empleado | cargo | lanza `ErrorDatos` |
| CA-81 | RN-18 | B con `"id": 0` en el empleado y `id_empleado` 0 en el contrato | cargo | lanza `ErrorDatos` |
| CA-82 | RN-18 | B con `"activo": 1` | cargo | lanza `ErrorDatos` |
| CA-83 | RN-18 | B con `"cargo": "director"` | cargo | lanza `ErrorDatos` |
| CA-84 | RN-18 | B con `"tipo": "becario"` en el contrato | cargo | lanza `ErrorDatos` |
| CA-85 | RN-18 | B con `"nombre": "A"` | cargo | lanza `ErrorDatos` |
| CA-86 | RN-18 | B con `"email": "no-es-un-email"` | cargo | lanza `ErrorDatos` |
| CA-87 | RN-18 | B con el campo desconocido `"telefono": "600"` en el empleado | cargo | lanza `ErrorDatos` |
| CA-88 | RN-18 | dos empleados con `"id": 1` (emails distintos) y `siguiente_id_empleado=2` | cargo | lanza `ErrorDatos` |
| CA-89 | RN-18 | dos empleados (ids 1 y 2) con emails `ana@empresa.com` y `ANA@empresa.com`, `siguiente_id_empleado=3` | cargo | lanza `ErrorDatos` |
| CA-90 | RN-18 | dos contratos con `"id_contrato": 1` y `siguiente_id_contrato=2` | cargo | lanza `ErrorDatos` |
| CA-91 | RN-18 | B con `"id_empleado": 99` en el contrato | cargo | lanza `ErrorDatos` |
| CA-92 | RN-18 | B con `"siguiente_id_empleado": 1` (igual al id máximo) | cargo | lanza `ErrorDatos` |
| CA-93 | RN-18 | B con `"siguiente_id_contrato": 1` (igual al `id_contrato` máximo) | cargo | lanza `ErrorDatos` |
| CA-94 | RN-18 · RN-08 | B con `fecha_inicio` `2024-06-01` y `fecha_fin` `2024-05-31` | cargo | lanza `ErrorDatos` |
| CA-95 | RN-18 | B con `"salario_anual": 0` | cargo | lanza `ErrorDatos` |
| CA-96 | RN-18 | B con `"salario_anual": "30000"` (texto) | cargo | lanza `ErrorDatos` |
| CA-97 | RN-18 | B con `"fecha_inicio": "01/01/2024"` | cargo | lanza `ErrorDatos` |
| CA-98 | RN-15 · RN-18 | el fichero existe y está vacío (0 bytes) | cargo | lanza `ErrorDatos` |
| CA-99 | RN-18 | el fichero es `{"empleados":[],"contratos":[],"siguiente_id_empleado":0,"siguiente_id_contrato":1}` | cargo | lanza `ErrorDatos` |
| CA-100 | RN-19 | hay cargado el empleado 1 y el fichero se sustituye externamente por `{{no json` | llamo a `recargar()` y pido `GET /empleados` | `recargar()` lanza `ErrorDatos` y el `GET` devuelve 200 con el empleado 1 (datos anteriores intactos) |
| CA-101 | RN-19 | ruta A configurada con el empleado 1 cargado, y fichero B con contenido `{{no json` | llamo a `configurar(B)` y pido `GET /empleados` | `configurar` lanza `ErrorDatos` y el `GET` devuelve 200 con el empleado 1 |
| CA-102 | RN-19 | mismo estado que CA-101, tras el `configurar(B)` fallido | hago un `POST /empleados` válido con otro email | 201; el fichero A contiene los 2 empleados y el contenido del fichero B no cambia |
| CA-103 | RN-19 · RN-10 | hay datos cargados de una ruta A y la ruta C no existe | llamo a `configurar(C)` y pido `GET /empleados` | `configurar` no falla y el `GET` devuelve 200 y `[]` |

### Durabilidad del guardado (RN-12, RN-16, RN-17)

En CA-104 a CA-107 el test sustituye `os.fsync` con `monkeypatch.setattr(os, "fsync", ...)` y usa `TestClient(app, raise_server_exceptions=False)` y una ruta temporal.

| ID | Endpoint / Regla | Dado | Cuando | Entonces |
|----|------------------|------|--------|----------|
| CA-104 | RN-12 | `os.fsync` y `os.replace` están sustituidas por envoltorios que anotan su llamada en una lista y delegan en las funciones reales | hago un `POST /empleados` válido | 201 y, en la lista, hay al menos una llamada a `fsync` y la primera llamada a `fsync` es anterior a la primera llamada a `replace`; el argumento de `fsync` es un entero (descriptor) |
| CA-105 | RN-12 · RN-16 | `os.fsync` está sustituida por una función que lanza `OSError("disco lleno")` | hago un `POST /empleados` válido | 500 con cuerpo exacto `{"detail":"Error interno del servidor"}`, sin el texto `disco lleno` en el cuerpo |
| CA-106 | RN-17 · RN-12 (suposicion) | sin empleados (tras `reset()`) y `os.fsync` sustituida como en CA-105 | hago un `POST /empleados` válido con `{"nombre":"Ana Ruiz","email":"ana@empresa.com","cargo":"desarrollador"}`; restauro con `monkeypatch.undo()`; pido `GET /empleados`; repito el mismo `POST` | el primer `POST` da 500; el `GET` da 200 y `[]`; el segundo `POST` da 201 con `id=1`; tras el primer `POST` el fichero tiene `empleados` vacío |
| CA-107 | RN-12 | `os.fsync` sustituida como en CA-105 | hago un `POST /empleados` válido | 500 y el directorio del fichero configurado contiene solo el fichero JSON (sin temporales) |

### Carga en el arranque (RN-20)

| ID | Endpoint / Regla | Dado | Cuando | Entonces |
|----|------------------|------|--------|----------|
| CA-108 | RN-20 | un fichero con contenido `{{no json` y la variable `EMPLEADOS_JSON` apuntando a él | ejecuto, con el directorio del proyecto como directorio de trabajo y `EMPLEADOS_JSON` en el entorno, el subproceso `sys.executable -I -c "import sys; sys.path.insert(0, ''); import app.main"` (`-I` aísla el intérprete y quita el directorio de trabajo de `sys.path`; el `sys.path.insert(0, '')` lo restituye para que `app` sea importable) | el subproceso termina con código de salida 0 y el contenido del fichero no cambia |
| CA-109 | RN-20 · RN-15 | ruta temporal configurada y, después de configurarla, el fichero se sustituye por `{{no json` | entro en `with TestClient(app):` | al entrar se lanza `app.storage.ErrorDatos` y el contenido del fichero no cambia |
| CA-110 | RN-20 · RN-10 | ruta temporal configurada y, después de configurarla, el fichero se sustituye por B | entro en `with TestClient(app) as cliente:` y pido `cliente.get("/empleados/1")` | 200 con el empleado 1 de B (la carga ocurre en el arranque) |

### Log del 500 (RN-21)

En CA-111 y CA-112 el test usa `caplog` (nivel `ERROR`), `os.replace` sustituida por una función que lanza `OSError("disco lleno")` y `TestClient(app, raise_server_exceptions=False)`.

| ID | Endpoint / Regla | Dado | Cuando | Entonces |
|----|------------------|------|--------|----------|
| CA-111 | RN-21 (suposicion) | fallo de guardado simulado | hago un `POST /empleados` válido | 500; el log capturado contiene un registro `ERROR` con `id_error=` seguido de 32 caracteres hexadecimales y el texto `disco lleno`; el identificador no aparece en el cuerpo ni en ninguna cabecera de la respuesta |
| CA-112 | RN-21 (suposicion) | fallo de guardado simulado | hago dos `POST /empleados` válidos (emails distintos) | ambos dan 500 y el log contiene dos identificadores `id_error=` distintos |

### Recorte de espacios en la carga (RN-18, RN-05)

Se usa el fichero base **B** de la sección anterior con SOLO el cambio indicado; "cargo" es llamar a `app.storage.recargar()`.

| ID | Endpoint / Regla | Dado | Cuando | Entonces |
|----|------------------|------|--------|----------|
| CA-113 | RN-18 · RN-05 | B con `"nombre": "   "` (solo espacios) | cargo | lanza `ErrorDatos` y el contenido del fichero no cambia |
| CA-114 | RN-18 · RN-05 (suposicion) | B con `"nombre": "  Ana Ruiz  "` | cargo y pido `GET /empleados/1` | la carga no falla; el `GET` devuelve 200 con `nombre="Ana Ruiz"` (recortado); el contenido del fichero no cambia |
| CA-115 | RN-18 · RN-05 | B con `"nombre": " A "` (1 carácter tras el recorte) | cargo | lanza `ErrorDatos` y el contenido del fichero no cambia |

### Recorte de espacios del email en la API (RN-05, RN-04)

| ID | Endpoint / Regla | Dado | Cuando | Entonces |
|----|------------------|------|--------|----------|
| CA-116 | POST /empleados · RN-05 | sin empleados | envío `{"nombre":"Ana Ruiz","email":"  ana@empresa.com  ","cargo":"desarrollador"}` | 201 con `email="ana@empresa.com"`; un `GET /empleados/1` posterior devuelve `ana@empresa.com` |
| CA-117 | POST /empleados · RN-05 | sin empleados | envío `"email":"   "` (solo espacios) | 422 |
| CA-118 | POST /empleados · RN-05 | sin empleados | envío `"email":"  no-es-un-email  "` | 422 |
| CA-119 | POST /empleados · RN-04 · RN-05 | existe un empleado con email `ana@empresa.com` | envío otro con email `"  ana@empresa.com  "` | 409 con `{"detail":"Ya existe un empleado con ese email"}` |
| CA-120 | PUT /empleados/{id} · RN-05 | existe el empleado 1 | envío `PUT /empleados/1` con `"email":"  ana.gil@empresa.com  "` y el resto válido | 200 con `email="ana.gil@empresa.com"`; un `GET /empleados/1` posterior lo devuelve recortado |
| CA-121 | PUT /empleados/{id} · RN-05 | existe el empleado 1 | envío `PUT /empleados/1` con `"email":"   "` | 422 y el empleado 1 no cambia |
| CA-122 | PUT /empleados/{id} · RN-04 · RN-05 | existen el empleado 1 (`ana@empresa.com`) y el 2 (`luis@empresa.com`) | envío `PUT /empleados/2` con `"email":"  ana@empresa.com  "` | 409 con `{"detail":"Ya existe un empleado con ese email"}` |
| CA-123 | PUT /empleados/{id} · RN-04 · RN-05 | existe el empleado 1 (`ana@empresa.com`) | envío `PUT /empleados/1` con `"email":"  ana@empresa.com  "` y otro nombre | 200 con `email="ana@empresa.com"` |

### Recorte de espacios del email en la carga (RN-18, RN-05)

Mismo fichero base **B** y mismo "cargo" que en la sección anterior de la carga.

| ID | Endpoint / Regla | Dado | Cuando | Entonces |
|----|------------------|------|--------|----------|
| CA-124 | RN-18 · RN-05 | B con `"email": "  ana@empresa.com  "` | cargo y pido `GET /empleados/1` | la carga no falla; el `GET` devuelve 200 con `email="ana@empresa.com"`; el contenido del fichero no cambia |
| CA-125 | RN-18 · RN-05 | B con `"email": "   "` (solo espacios) | cargo | lanza `ErrorDatos` y el contenido del fichero no cambia |
| CA-126 | RN-18 · RN-05 | B con `"email": "  no-es-un-email  "` | cargo | lanza `ErrorDatos` y el contenido del fichero no cambia |
| CA-127 | RN-18 · RN-04 · RN-05 | dos empleados (ids 1 y 2) con emails `ana@empresa.com` y `"  ana@empresa.com  "`, `siguiente_id_empleado=3` | cargo | lanza `ErrorDatos` por duplicado y el contenido del fichero no cambia |

## 8. Contrato para los tests

- La app se importa con `from app.main import app`; el cliente es `TestClient(app)`.
- `app.storage.ErrorDatos`: excepción (subclase de `Exception`) que lanzan la carga y validación del fichero cuando es inválido (RN-15, RN-18). No lleva mensaje fijado.
- `app.storage.configurar(ruta)`: fija la ruta del fichero JSON (ruta a un fichero temporal en los tests) y carga y valida su contenido de forma atómica: si lanza `ErrorDatos`, se conservan la ruta y los datos anteriores (RN-19). Ruta inexistente = sin datos.
- `app.storage.reset()`: deja la aplicación sin datos (sin empleados ni contratos), reinicia ambos contadores a 1 y persiste ese estado vacío en la ruta configurada. NO lee ni valida el fichero previo, por lo que funciona aunque su contenido sea inválido.
- `app.storage.recargar()`: lee y valida el contenido de la ruta configurada y, solo si es válido, sustituye por él los datos cargados (fichero inexistente = sin datos; fichero inválido = `ErrorDatos` y los datos anteriores NO se tocan, RN-15 y RN-19).
- Importar `app.storage` o `app.main` no lee el fichero (RN-20). La carga del arranque solo se ejecuta si el cliente se usa como gestor de contexto (`with TestClient(app) as cliente:`); los tests existentes, que usan `TestClient(app)` sin `with`, no la ejecutan. CA-108 comprueba la importación en un subproceso con `EMPLEADOS_JSON` en su entorno, lanzado con el comando exacto `sys.executable -I -c "import sys; sys.path.insert(0, ''); import app.main"` y el directorio del proyecto como directorio de trabajo (con `-I` solo no se puede importar `app`, porque quita ese directorio de `sys.path`).
- Punto de fallo del guardado (CA-74 y CA-75): `app/storage.py` DEBE hacer `import os` y guardar con la llamada `os.replace(temporal, ruta)` a través del módulo `os` (no `from os import replace`). Así el test provoca el fallo con `monkeypatch.setattr(os, "replace", funcion_que_lanza)`, donde la función lanza `OSError` (p. ej. `OSError("disco lleno")`). Cualquier excepción no controlada durante el guardado se traduce en el 500 `{"detail": "Error interno del servidor"}` (RN-16), con el detalle solo en el log.
- Punto de fallo de la durabilidad (CA-104 a CA-107): `app/storage.py` DEBE llamar a `os.fsync(descriptor)` a través del módulo `os`, antes de `os.replace`. El test lo sustituye con `monkeypatch.setattr(os, "fsync", ...)`; un fallo de `os.fsync` se trata igual que uno de `os.replace` (500 genérico, rollback RN-17, temporal borrado).
- Log del 500 (CA-111 y CA-112): se verifica con `caplog`; el registro se emite por cualquier logger que propague al logger raíz.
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
| Contenido inválido del fichero | ¿Qué reglas debe cumplir `empleados.json` al cargarse? ¿Se admiten claves extra en la raíz? | RN-18: las mismas reglas que los modelos de la API, con tipos estrictos, unicidad, integridad referencial y contadores mayores que el id máximo; claves extra en la raíz se rechazan. CA-79 `(suposicion)`. |
| Fallo de recarga | Si `recargar`/`configurar` fallan, ¿se conservan los datos anteriores? | Sí (RN-19): sin cambios de ruta ni de datos. |
| Arranque con fichero inválido | ¿Debe arrancar la API sin datos o fallar? | Fallar con `ErrorDatos` (RN-20), para no sobrescribir datos buenos con un estado vacío en la primera escritura. |
| Durabilidad | ¿Basta `os.replace` o se exige que los datos lleguen a disco? | `flush` + `os.fsync` del temporal antes de `os.replace` (RN-12); no se sincroniza el directorio (fuera de alcance). |
| Log con id de correlación | ¿Qué formato de id se espera en el log del 500? | RN-21: `id_error=` + uuid4 hexadecimal de 32 caracteres, solo en el log. Formato elegido por arquitectura. CA-111 y CA-112 `(suposicion)`. |
| Espacios laterales en la carga | ¿Un `nombre` del fichero con espacios laterales se rechaza o se acepta recortado? | RN-18: igual que la API (RN-05), se recorta antes de validar la longitud y se almacena recortado. Fichero no reescrito en la carga. CA-114 `(suposicion)`. |
| Espacios laterales en el `email` | ¿Se recortan los espacios del `email` en la API y en la carga? | Decisión firme del humano (no suposición): RN-05 cubre `nombre` y `email` en la API y en la carga (RN-18); se recorta antes de validar formato y unicidad. Sustituye a la suposición anterior de que el `email` no se recortaba. CA-116…CA-127. |
| Tipo de contrato "prácticas" | ¿Se acepta `prácticas` con tilde o solo `practicas`? | Decisión firme del humano (no suposición): solo `practicas`; la variante con tilde no se normaliza y se rechaza con 422. CA-128. |
| Fichero ilegible | ¿Un fichero sin permisos de lectura o no UTF-8 es corrupto? | Sí, se trata como inválido (`ErrorDatos`, RN-15); sin CA propio. |

## 10. Historial de cambios

| Versión | Fecha | Cambio | CA afectados |
|---------|-------|--------|--------------|
| 1.0 | 2026-12-03 | Versión inicial para el dominio empleados y contratos (sustituye la spec del inventario) | CA-01…CA-74 |
| 1.1 | 2026-12-04 | Fija el punto de fallo del guardado (`import os` + `os.replace(temporal, ruta)`), 500 genérico ante cualquier excepción de guardado, RN-17 (revertir memoria, suposicion) y `raise_server_exceptions=False` en el contrato de tests. Vocabulario: "almacén" sustituido por "sin empleados" / "datos cargados" / "almacenamiento" | CA-01, CA-16, CA-64, CA-68, CA-71 (solo redacción); CA-74 (precisa el mecanismo) |
| 1.2 | 2026-12-04 | Nuevo CA-75 que verifica RN-17 (estado y fichero tras fallo de guardado). La excepción simulada en CA-74, RN-16 y sección 8 pasa a ser explícitamente `OSError`. Sección 8: `monkeypatch.undo()` y lectura del fichero en CA-75. Sección 9: la duda del fallo de guardado ya tiene CA propio | CA-74 (precisa `OSError`); CA-75 (nuevo) |
| 1.3 | 2026-12-04 | Aclaraciones de redacción: el 500 solo por fallo interno inesperado (sección 5) y papel de la memoria como copia de trabajo (sección 3) | Ninguno (solo redacción) |
| 1.4 | 2026-12-05 | Hallazgos del informe qa-tester sobre app v1.3: carga validada (RN-18) con excepción `app.storage.ErrorDatos`; `flush` + `os.fsync` antes de `os.replace` (RN-12); `configurar` y `recargar` atómicos (RN-19); sin lectura al importar y carga en el arranque/lifespan (RN-20); log del 500 con `id_error` (RN-21). RN-10, RN-15, RN-16, RN-17 y sección 8 actualizadas. Fuera de alcance: índice de contratos, copia en escrituras rechazadas, `fsync` de directorio | CA-67 (precisa `ErrorDatos`); CA-76…CA-112 (nuevos) |
| 1.4.1 | 2026-12-05 | Corrección de CA-108 (hallazgo del tester): el comando `sys.executable -I -c "import app.main"` no puede importar `app` porque `-I` quita el directorio de trabajo de `sys.path`; el comando pasa a `-I -c "import sys; sys.path.insert(0, ''); import app.main"` (sección 8 alineada). Redacción de `recargar` en sección 8 coherente con RN-19 (sustituye datos solo si el fichero es válido). Subida de parche porque no cambia el comportamiento exigido a la app, solo la forma de verificarlo | CA-108 (solo comando) |
| 1.4.2 | 2026-12-05 | Hallazgo del qa-tester sobre app v1.4.1: la carga de `empleados.json` no recortaba espacios en `nombre`, así que `"   "` pasaba la longitud mínima mientras la API lo rechaza. RN-18 fija que la carga aplica el recorte de RN-05 antes de validar y almacena el nombre recortado (suposicion); sección 9 con la duda | CA-113…CA-115 (nuevos) |
| 1.4.3 | 2026-12-05 | Decisión del humano: la API y la carga tratan igual el `email`. RN-05 pasa a cubrir `nombre` y `email` (recorte de espacios laterales antes de validar formato, unicidad y guardar; 422 si solo espacios o formato inválido), la fila `email` de 4.2 y RN-04 lo reflejan, RN-18 aplica el mismo recorte y validación al `email` de la carga (almacenado recortado, fichero no reescrito) y se corrige la suposición de la sección 9. Formaliza en la spec un comportamiento que el código ya tenía en la API | CA-116…CA-127 (nuevos) |
| 1.4.4 | 2026-12-05 | Decisión del humano: el único valor aceptado del tipo de contrato es `practicas`; `prácticas` con tilde no se normaliza y se rechaza con 422. Nota del enum (4.3) y sección 9 actualizadas (retoque posterior: la nota del enum ya no menciona "otras mayúsculas", que la petición no trata). Formaliza un comportamiento que el código ya tenía | CA-128 (nuevo) |
