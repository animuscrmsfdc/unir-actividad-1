# Tareas — API de empleados y contratos laborales

Spec de referencia: `docs/spec.md` v1.4.4. Orden de implementación (T-18 es el cambio de la v1.4.3 para la API y T-17 se amplía con la carga del `email`; T-17 es además el cambio de la v1.4.2; T-12 a T-16 son los cambios de la v1.4, posteriores a T-01…T-11).

## T-01 — Modelos y enumerados
- **Qué** — Definir `Cargo`, `TipoContrato` y los modelos de entrada y salida con sus validaciones y rechazo de campos desconocidos.
- **Ficheros** — `app/models.py`
- **Criterios** — CA-03, CA-04, CA-05, CA-06, CA-07, CA-09, CA-14, CA-15, CA-32, CA-41, CA-42, CA-43, CA-44, CA-45, CA-46, CA-47, CA-128
- **Hecho cuando** — Los modelos aceptan y rechazan exactamente los casos de esos CA, incluido el rechazo de `prácticas` con tilde (solo `practicas` es válido) (verificable vía endpoints en T-06 y T-10).

## T-02 — Almacenamiento: carga y guardado atómico
- **Qué** — Cargar `empleados.json` al iniciar, guardarlo con fichero temporal + `os.replace`, ruta configurable (`EMPLEADOS_JSON`, `configurar`), `recargar` y `reset`, y revertir la memoria si el guardado falla.
- **Ficheros** — `app/storage.py`
- **Criterios** — CA-64, CA-66, CA-67, CA-70, CA-72, CA-73, CA-74 (punto de fallo), CA-75 (rollback)
- **Hecho cuando** — Recarga conserva datos, fichero inexistente arranca sin datos, fichero corrupto lanza error sin tocar el fichero, `reset()` deja ids a 1; `storage.py` hace `import os` y guarda con `os.replace(temporal, ruta)` (vía módulo, no `from os import replace`), elimina el temporal si falla y deja propagar la excepción; tras un `OSError` en `os.replace` la memoria (empleados, contratos y contadores) vuelve al estado previo y el fichero conserva su contenido anterior (RN-17): con `os.replace` restaurada, `GET /empleados` da `[]` y el siguiente alta recibe `id=1` (CA-75).

## T-03 — Almacenamiento: operaciones con índice y bloqueo
- **Qué** — Operaciones de empleados y contratos con diccionario por id (O(1)), contadores persistidos, email único y bloqueo en escrituras; guardar solo tras cambios.
- **Ficheros** — `app/storage.py`
- **Criterios** — CA-13, CA-51, CA-65, CA-68, CA-69, CA-71
- **Hecho cuando** — 20 altas concurrentes dan ids únicos; las lecturas y peticiones rechazadas no escriben el fichero.

## T-04 — Aplicación y manejo de errores
- **Qué** — Crear la app, registrar routers y devolver 500 genérico sin trazas ante cualquier excepción no controlada (también un fallo de `os.replace` al guardar), registrando el detalle solo en el log.
- **Ficheros** — `app/main.py`
- **Criterios** — CA-10, CA-11, CA-74
- **Hecho cuando** — JSON inválido o no objeto da 422 y, con `os.replace` sustituida por una función que lanza `OSError`, un `POST /empleados` válido da 500 con `{"detail":"Error interno del servidor"}` sin traza ni rutas (cliente con `raise_server_exceptions=False`).

## T-05 — POST /empleados
- **Qué** — Alta de empleado con 201 y 409 por email duplicado.
- **Ficheros** — `app/routers/empleados.py`
- **Criterios** — CA-01, CA-02, CA-08, CA-12, CA-60
- **Hecho cuando** — Esos CA pasan.

## T-06 — GET /empleados y GET /empleados/{id}
- **Qué** — Listado con filtros `cargo` y `activo`, y detalle con 404.
- **Ficheros** — `app/routers/empleados.py`
- **Criterios** — CA-16, CA-17, CA-18, CA-19, CA-20, CA-21, CA-22, CA-23, CA-24, CA-25, CA-26
- **Hecho cuando** — Esos CA pasan.

## T-07 — PUT /empleados/{id}
- **Qué** — Actualización completa con 404, 409 y 422.
- **Ficheros** — `app/routers/empleados.py`
- **Criterios** — CA-27, CA-28, CA-29, CA-30, CA-31, CA-33, CA-61
- **Hecho cuando** — Esos CA pasan.

## T-08 — DELETE /empleados/{id}
- **Qué** — Baja lógica idempotente.
- **Ficheros** — `app/routers/empleados.py`
- **Criterios** — CA-34, CA-35, CA-36, CA-37, CA-62
- **Hecho cuando** — Esos CA pasan.

## T-09 — POST /empleados/{id}/contratos
- **Qué** — Registrar contrato en empleado existente (incluso inactivo, sin comprobar solapes).
- **Ficheros** — `app/routers/contratos.py`
- **Criterios** — CA-38, CA-39, CA-40, CA-48, CA-49, CA-50, CA-63
- **Hecho cuando** — Esos CA pasan.

## T-10 — GET /empleados/{id}/contratos
- **Qué** — Listar contratos del empleado con filtro `vencidos`.
- **Ficheros** — `app/routers/contratos.py`
- **Criterios** — CA-52, CA-53, CA-54, CA-55, CA-56, CA-57, CA-58, CA-59
- **Hecho cuando** — Esos CA pasan.

## T-11 — Registro de routers
- **Qué** — Incluir ambos routers en la app y comprobar la persistencia de extremo a extremo.
- **Ficheros** — `app/main.py`
- **Criterios** — CA-64, CA-65 (integración)
- **Hecho cuando** — La suite completa pasa y `mypy app` queda limpio tras el refactor.

## T-12 — Carga validada de `empleados.json`
- **Qué** — Validar todo el contenido del fichero al cargarlo (RN-18) y lanzar `app.storage.ErrorDatos` sin modificar el fichero.
- **Ficheros** — `app/storage.py`
- **Criterios** — CA-67, CA-76, CA-77, CA-78, CA-79, CA-80, CA-81, CA-82, CA-83, CA-84, CA-85, CA-86, CA-87, CA-88, CA-89, CA-90, CA-91, CA-92, CA-93, CA-94, CA-95, CA-96, CA-97, CA-98, CA-99
- **Hecho cuando** — `recargar()` acepta el fichero de CA-76 y lanza `ErrorDatos` en cada caso inválido, con el fichero intacto; JSON inválido y fichero vacío también lanzan `ErrorDatos`.

## T-13 — Guardado duradero (`fsync`)
- **Qué** — Volcar (`flush`) y forzar a disco con `os.fsync` el temporal antes de `os.replace`; un fallo de `fsync` es un fallo de guardado.
- **Ficheros** — `app/storage.py`
- **Criterios** — CA-104, CA-105, CA-106, CA-107
- **Hecho cuando** — `storage.py` llama a `os.fsync(descriptor)` vía módulo `os` antes de `os.replace`; con `os.fsync` que lanza `OSError`, el `POST` da 500 genérico, la memoria y el fichero quedan como antes (RN-17) y no queda temporal.

## T-14 — `configurar` y `recargar` atómicos
- **Qué** — Cargar y validar en una estructura aparte y sustituir ruta y datos solo si la carga tiene éxito.
- **Ficheros** — `app/storage.py`
- **Criterios** — CA-100, CA-101, CA-102, CA-103
- **Hecho cuando** — Tras un `ErrorDatos` en `configurar` o `recargar`, ruta y datos anteriores siguen vigentes y las escrituras van a la ruta anterior; `configurar` a una ruta inexistente deja datos vacíos.

## T-15 — Carga en el arranque (lifespan)
- **Qué** — Quitar cualquier lectura del fichero al importar y cargar en el evento de arranque; un fichero inválido hace fallar el arranque.
- **Ficheros** — `app/storage.py`, `app/main.py`
- **Criterios** — CA-108, CA-109, CA-110
- **Hecho cuando** — Importar `app.main` con `EMPLEADOS_JSON` apuntando a un JSON corrupto termina con código 0; `with TestClient(app)` lanza `ErrorDatos` con fichero inválido y carga los datos con fichero válido.

## T-16 — Log del 500 con identificador de error
- **Qué** — Registrar cada 500 con `id_error=<uuid4 hex de 32 caracteres>` y la traza, sin devolver el identificador al cliente.
- **Ficheros** — `app/main.py`
- **Criterios** — CA-111, CA-112
- **Hecho cuando** — Con un fallo de guardado simulado, `caplog` contiene un registro `ERROR` con `id_error=` y `disco lleno`; el cuerpo y las cabeceras no contienen el id; dos 500 usan ids distintos.

## T-17 — Recorte de espacios en la carga
- **Qué** — Aplicar en la carga de `empleados.json` el recorte de espacios laterales de `nombre` y `email` antes de validar longitud, formato y unicidad (RN-18 con RN-05) y almacenarlos recortados.
- **Ficheros** — `app/models.py` (modelo de carga del empleado), `app/storage.py` si hiciera falta
- **Criterios** — CA-113, CA-114, CA-115, CA-124, CA-125, CA-126, CA-127
- **Hecho cuando** — `recargar()` lanza `ErrorDatos` con `nombre` `"   "` o `" A "`, con `email` `"   "` o `"  no-es-un-email  "`, y con dos emails que solo difieren en espacios laterales, dejando el fichero intacto; con `nombre` `"  Ana Ruiz  "` o `email` `"  ana@empresa.com  "` carga sin error y `GET /empleados/1` devuelve los valores recortados.

## T-18 — Recorte del email en la API
- **Qué** — Recortar los espacios laterales del `email` en `POST` y `PUT /empleados` antes de validar formato, comprobar unicidad (RN-04) y guardar (RN-05).
- **Ficheros** — `app/models.py` (modelos de entrada), `app/routers/empleados.py` si hiciera falta
- **Criterios** — CA-116, CA-117, CA-118, CA-119, CA-120, CA-121, CA-122, CA-123
- **Hecho cuando** — `POST`/`PUT` con `"  ana@empresa.com  "` devuelven el email recortado y un `GET` posterior también; `"   "` y `"  no-es-un-email  "` dan 422 sin cambiar datos; un email que solo difiere en espacios de otro empleado da 409; reenviar el propio email con espacios en `PUT` da 200.

## Cobertura
CA-01 a CA-128 cubiertos. CA-128 T-01. CA-113 a CA-115 y CA-124 a CA-127 T-17; CA-116 a CA-123 T-18. CA-76 a CA-112: 76-99 y 67 T-12; 100-103 T-14; 104-107 T-13; 108-110 T-15; 111-112 T-16. CA-01 a CA-75: 01-02 T-05; 03-07, 09 T-01; 08, 12 T-05; 10-11 T-04; 13 T-03; 14-15 T-01; 16-26 T-06 (y T-01 para 25-26 por tipado de ruta); 27-33 T-07 (32 T-01); 34-37 T-08; 38-40, 48-50 T-09; 41-47 T-01; 51 T-03; 52-59 T-10; 60 T-05; 61 T-07; 62 T-08; 63 T-09; 64, 66, 67, 70, 72, 73 T-02; 65, 68, 69, 71 T-03; 74 T-04 (manejo del 500) y T-02 (punto de fallo `os.replace`); 75 T-02 (rollback de memoria; el 500 depende de T-04 y el alta de T-05).
