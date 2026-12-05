# ADR-0001: Carga validada, durabilidad y arranque del almacenamiento (spec v1.4)

- Estado: implementado (127 tests en verde, mypy sin errores, refactor aplicado)
- Fecha: 2026-12-05
- Origen: hallazgos del informe qa-tester sobre app v1.3
- Spec: `docs/spec.md` v1.4.3 (RN-04, RN-05, RN-10, RN-12, RN-15 a RN-21; CA-76 a CA-127).
  - 1.4.1: corrige solo el comando del subproceso de CA-108. Con `-I` no se puede importar `app`, así que se añade `sys.path.insert(0, '')`.
  - 1.4.2: recorte de espacios en `nombre` al cargar (CA-113 a CA-115).
  - 1.4.3: recorte de `email` en la API y en la carga (CA-116 a CA-127).

## Contexto

La v1.3 carga `empleados.json` al importar `app.storage`, sin validar su contenido, y guarda con `os.replace` sin forzar la escritura a disco. El QA detectó que un fichero corrupto o editado a mano podía cargarse en un estado incoherente y que un fallo de energía podía perder o truncar datos. La petición del cliente solo exige "carga al iniciar, guarda tras cada cambio", sin definir estos casos.

## Decisiones

### 1. Carga validada con excepción propia (RN-18)

Al cargar se valida todo el fichero con las reglas de los modelos: tipos estrictos, enums, ids y emails únicos, contratos con empleado existente, `siguiente_id_*` mayor que el id máximo y raíz con las 4 claves. Cualquier incumplimiento lanza `app.storage.ErrorDatos` y el fichero no se modifica.

- Suposición: las claves extra en la raíz se rechazan.
- Suposición: un fichero ilegible o no UTF-8 se trata como inválido, sin CA propio.

### 2. Durabilidad en el guardado (RN-12)

`flush` + `os.fsync` (vía módulo `os`) antes de `os.replace`. Un fallo de `fsync` es un fallo de guardado: 500 genérico, rollback de memoria (RN-17) y temporal borrado.

- No se hace `fsync` del directorio tras `os.replace`: se acepta el riesgo residual por simplicidad.

### 3. `configurar` y `recargar` atómicos (RN-19)

Se carga y valida primero y solo entonces se sustituyen ruta y datos. Si falla, se conservan los anteriores. `configurar` con una ruta inexistente es válido y deja la app sin datos. `reset()` no lee el fichero previo.

- Cambia el comportamiento previo de `recargar` ("descarta los datos").

### 4. Carga en el arranque, no al importar (RN-20)

Importar `app.storage` o `app.main` no lee el fichero. La carga se hace en el lifespan de FastAPI. Un fichero inválido hace fallar el arranque con `ErrorDatos`.

- Cambia el comportamiento previo: antes se arrancaba con lo que hubiera.
- Alternativa descartada: arrancar vacío con un fichero inválido. La primera escritura sobrescribiría datos recuperables.
- Los `TestClient` sin `with` no ejecutan el lifespan; los tests cargan datos con `configurar`/`recargar`.

### 5. Log del 500 con id de correlación (RN-21)

El 500 registra un `ERROR` con `id_error=` + uuid4 hex (32 caracteres). El id no se devuelve al cliente. Se verifica con `caplog`.

- Suposición: el formato del id lo fija la spec (CA-111 y CA-112).

### 6. Recorte de espacios en `nombre` y `email` (RN-04, RN-05, RN-18; spec v1.4.2 y v1.4.3)

El QA detectó que un `nombre` de solo espacios pasaba la carga aunque la API lo rechaza. Al revisarlo se vio que la spec no recogía el recorte del `email`, que existía solo en el código (`str_strip_whitespace` en `EmpleadoCrear`). El cambio entra por la spec.

- RN-05 cubre `nombre` y `email` en la API: se recortan los espacios laterales antes de validar, comprobar unicidad (RN-04) y guardar. Un `email` de solo espacios o inválido tras recortar es 422.
- La carga aplica el mismo recorte antes de validar longitud y formato. El valor válido se acepta y queda recortado en memoria. La carga no reescribe el fichero: el valor recortado llega a disco en la siguiente escritura con éxito.
- Dos emails que solo difieren en espacios laterales o en mayúsculas son duplicados.
- Decisión del humano: igualar carga y API para el `email`, en lugar de dejarlo como suposición.
- Implementación: `nombre` se recorta con un `field_validator(mode="before")` en `EmpleadoFichero`. El `email` lo recorta `EmailStr`/`validate_email` de pydantic, que documenta ese recorte.

## Consecuencias

- Positivas: no se pierden datos por un fichero corrupto ni por un corte de energía; un estado en memoria incoherente ya no es posible tras una carga; importar el módulo no tiene efectos secundarios.
- Negativas: un JSON corrupto impide arrancar la API hasta repararlo a mano; `fsync` añade latencia a cada escritura; los tests que necesiten el arranque deben usar `with TestClient(app)`.
- Seguridad: no se añade superficie; ni `recargar` ni `configurar` son endpoints y los detalles de `ErrorDatos` no salen por HTTP.

### Riesgos conocidos aceptados (auditoría QA de la implementación)

- El recorte del `email` en la carga depende de un comportamiento documentado de pydantic (2.14.4) y email-validator (2.4.0) que el proyecto no controla, y `requirements.txt` no fija versiones. Una versión futura que lo cambie rompería RN-18; CA-124 a CA-127 lo detectarían.
- Con tabuladores o saltos de línea laterales en el `email`, la API lo acepta y la carga lo rechaza. La spec solo habla de espacios laterales.
- `mkstemp` crea el temporal con permisos 0600 y `os.replace` los hereda: un `empleados.json` con otros permisos pasa a 0600.
- `escribir` hace una copia profunda del estado en cada escritura, incluso en las rechazadas. Coste O(n) por operación, fuera de alcance.

### Refactor

`/refactor` completó el tipado (incluido `storage.py`, sin `json.loads("{}")`), `Annotated` con `Path()` y `Query()`, `response_model` y docstrings, sin cambiar el comportamiento. Queda como propuesta futura un retorno tipado de `storage.actualizar_empleado`, que hoy devuelve `Registro | str` y obliga a un `cast` en el router.

## Fuera de alcance

Índice de contratos por empleado, optimizar la copia en escrituras rechazadas, `fsync` del directorio, reparación automática del fichero y tipado/estilo (este último va a `/refactor`).
