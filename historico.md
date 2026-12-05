# 📘 Histórico de desarrollo: API de empleados y contratos laborales

**Fecha de inicio:** 2026-12-03
**Última actualización:** 2026-12-05
**Estado final:** ✅ Completado (135/135 tests en verde, sin warnings, `mypy app` sin errores)

---

## 📋 Resumen ejecutivo

API REST con FastAPI de un directorio de empleados y los contratos laborales asociados, con persistencia en `empleados.json`. Desarrollada con SDD (Spec-Driven Development) y un equipo de subagentes, con validación humana entre cada paso:

```text
arquitecto -> tester -> desarrollador -> qa-tester -> /refactor
```

El trabajo tuvo cuatro ciclos:

1. **Ciclo inicial (spec v1.0 a v1.3):** API completa con 74 criterios de aceptación, más el CA-75 de rollback. Commit `6dcc0d9`.
2. **Ciclo de endurecimiento (spec v1.4 a v1.4.3):** cambios surgidos de los hallazgos del qa-tester. PR #1, rama `fix/qa-carga-y-guardado`.
3. **Ciclo de mantenimiento:** eliminación del warning de `httpx` (PR #2) e ignorado de `empleados.json` (PR #3).
4. **Ciclo de cobertura de enums:** tests que faltaban al comparar la petición del cliente con la suite. Rama `test/cobertura-enums`.

**Resultado:** 128 criterios de aceptación (CA-01 a CA-128) verificados por 135 tests (8 casos añadidos en el ciclo 4) y 18 tareas (T-01 a T-18).

---

## 📥 Entrada del cliente

- **Documento:** `docs/peticion_cliente.md` (actividad 1 del módulo 2, caso práctico individual). Nadie lo modifica.
- **Requisitos:**
  - Modelos `Empleado` y `Contrato` con enums de cargo y tipo de contrato.
  - CRUD de empleados con baja lógica.
  - `POST` y `GET` de contratos de un empleado, con filtro `vencidos=true`.
  - Persistencia en `empleados.json`: carga al iniciar, guardado tras cada cambio.
  - Al menos cuatro pruebas con pytest y TestClient.

**Endpoints (7):**

| Método y ruta | Descripción |
| --- | --- |
| `POST /empleados` | Alta, 201 |
| `GET /empleados` | Listado con filtros `cargo` y `activo` |
| `GET /empleados/{id}` | Detalle, 404 si no existe |
| `PUT /empleados/{id}` | Actualización |
| `DELETE /empleados/{id}` | Baja lógica (`activo=False`) |
| `POST /empleados/{id}/contratos` | Registrar contrato |
| `GET /empleados/{id}/contratos` | Listar contratos, filtro `vencidos=true` |

---

## 🏗️ Ciclo 1: API completa (spec v1.0 a v1.3)

| Versión | Fecha | Cambio |
| --- | --- | --- |
| 1.0 | 2026-12-03 | Spec inicial del dominio empleados y contratos: CA-01 a CA-74 |
| 1.1 | 2026-12-04 | Fija el punto de fallo del guardado (`os.replace`), 500 genérico ante cualquier excepción de guardado y RN-17 (revertir la memoria) |
| 1.2 | 2026-12-04 | Nuevo CA-75 que verifica RN-17; la excepción simulada pasa a ser `OSError` |
| 1.3 | 2026-12-04 | Aclaraciones de redacción: el 500 solo por fallo interno inesperado y papel de la memoria como copia de trabajo |

**Resultado:** ✅ 75 tests en verde y mypy sin errores. Este ciclo lo recoge el commit `6dcc0d9`.

---

## 🔒 Ciclo 2: endurecimiento del almacenamiento (spec v1.4 a v1.4.3)

### 🎯 Origen

El informe del qa-tester sobre la app v1.3 detectó que `empleados.json` se leía al importar `app.storage` sin validarlo y que el guardado no forzaba la escritura a disco. El cambio de comportamiento entra siempre por la spec. Las decisiones están en [adr/0001](adr/0001-carga-validada-y-durabilidad-del-almacenamiento.md).

### 🔄 Secuencia

| Paso | Agente | Resultado |
| --- | --- | --- |
| 1 | 📐 arquitecto | Spec v1.4: CA-76 a CA-112, T-12 a T-16 |
| 2 | 🧪 tester | Fase roja: 36 fallan, 76 pasan. Detecta que CA-108 era incorrecto en la spec |
| 3 | 📐 arquitecto | Spec v1.4.1: corrige el comando del subproceso de CA-108 y la redacción de `recargar` |
| 4 | 💻 desarrollador | 112 passed, mypy sin errores |
| 5 | 🔍 qa-tester | OK con warnings. Hueco en RN-18: `nombre` de solo espacios pasaba la carga |
| 6 | 📐 arquitecto | Spec v1.4.2: recorte de `nombre` en la carga (CA-113 a CA-115, T-17) |
| 7 | 📐 arquitecto | Detiene el trabajo: la spec no recogía el recorte del `email` en la API. El humano aprueba formalizarlo |
| 8 | 📐 arquitecto | Spec v1.4.3: recorte de `email` en API y carga (CA-116 a CA-127, T-17 ampliada y T-18) |
| 9 | 🧪 tester | 3 fallan (CA-113 a CA-115) y 124 pasan. CA-116 a CA-127 ya se cumplían en el código |
| 10 | 💻 desarrollador | Validador `recortar_nombre` en `EmpleadoFichero`: 127 passed, mypy sin errores |
| 11 | 🔍 qa-tester | OK con warnings. Confirma que el recorte del `email` en la carga lo hace pydantic |
| 12 | ♻️ /refactor | Tipado completo, `Annotated`, `response_model` y docstrings: 127 passed, mypy sin errores |
| 13 | 🔍 qa-tester (fase refactor) | OK con warnings, sin cambios de comportamiento |

### 🧭 Decisiones de diseño (spec)

- **Carga validada (RN-18):** tipos estrictos, enums, ids y emails únicos, contratos con empleado existente, `siguiente_id_*` mayor que el id máximo y raíz con las 4 claves. Los fallos lanzan `app.storage.ErrorDatos` y no se sobrescribe el fichero.
- **Durabilidad (RN-12):** `flush` y `os.fsync` antes de `os.replace`. Un fallo de `fsync` es un fallo de guardado: 500 genérico, rollback de memoria y temporal borrado.
- **`configurar` y `recargar` atómicos (RN-19):** si fallan se conservan ruta y datos anteriores.
- **Arranque (RN-20):** importar `app.storage` o `app.main` no lee el fichero. La carga va en el lifespan y un fichero inválido hace fallar el arranque.
- **Log del 500 (RN-21):** `id_error=` más uuid4 hex, que no se devuelve al cliente.
- **Recorte de espacios (RN-04, RN-05, RN-18):** `nombre` y `email` se recortan en la API y en la carga. La carga no reescribe el fichero.

### ⚠️ Suposiciones que cambian el comportamiento de la v1.3

- Un `recargar` fallido conserva los datos anteriores (antes los descartaba).
- Un fichero inválido hace fallar el arranque (antes se arrancaba con lo que hubiera).

---

## 🧹 Ciclo 3: mantenimiento tras el merge

| PR | Rama | Cambio |
| --- | --- | --- |
| #1 | `fix/qa-carga-y-guardado` | Ciclo 2 completo (commit `8ebb8b4`) |
| #2 | `fix/httpx2-testclient` | `httpx` pasa a `httpx2` en `requirements.txt` y en la tabla de dependencias de `AGENTS.md` (commit `ce86895`) |
| #3 | `chore/gitignore-empleados-json` | `empleados.json` entra en `.gitignore` (commit `619e86e`) |

### 🔧 Warning eliminado

- **Aviso:** `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead`.
- **Causa:** `starlette.testclient` (usado por `fastapi.testclient`) deprecó `httpx` y pide `httpx2`. No venía del código del proyecto sino de la dependencia declarada.
- **Arreglo:** sustituir `httpx` por `httpx2` (PyPI, versión 2.18.0 al instalar). No hizo falta tocar código ni tests.
- **Verificación:** tras reinstalar dependencias, 127 passed sin warnings y mypy sin errores.

### 🗂️ `empleados.json` fuera del repositorio

- Es el estado de ejecución de la API (lo creó una prueba manual con `curl`), no código.
- Los tests no lo usan: `conftest.py` redirige el almacenamiento a un fichero temporal.
- La app lo crea en la primera escritura (RN-10), así que no hace falta entregarlo. Conviene borrarlo antes de comprimir la entrega.

---

## 🧪 Ciclo 4: cobertura de enums

Al comparar `docs/peticion_cliente.md` con los 127 tests existentes antes de este ciclo, todos los requisitos tenían prueba, pero tres valores de enum nunca se ejercitaban. Los tests de cada valor (CA-01 y CA-38) cubren comportamiento ya especificado. El rechazo de `prácticas` con tilde no tenía criterio propio, así que el humano fijó la regla y entró por la spec (v1.4.4, CA-128). El código no cambia.

| Paso | Agente | Resultado |
| --- | --- | --- |
| 1 | 🧪 tester | 3 tests nuevos (8 casos con la parametrización): 135 passed. No toca `app/` ni `docs/` |
| 2 | 🔍 qa-tester | OK con warnings. La regla de la tilde no tiene criterio en la spec y la etiqueta `# CA-45` no le corresponde |
| 3 | 📐 arquitecto | Spec v1.4.4: CA-128 (`prácticas` con tilde devuelve 422 y no crea contrato), nota del enum y duda cerrada como decisión firme. CA-128 en T-01 |
| 4 | 🧪 tester | Test de la tilde etiquetado `# CA-128`, con el escenario literal: contrato 1 previo y la lista sigue con solo ese contrato. 135 passed |

- **Cargo (CA-01):** `test_alta_empleado_cada_cargo` da de alta un empleado con `desarrollador`, `analista`, `manager` y `soporte`. Antes `soporte` solo aparecía en un cuerpo de PUT.
- **Tipo de contrato (CA-38):** `test_alta_contrato_cada_tipo` cubre `indefinido`, `temporal` y `practicas`. `practicas` no se probaba nunca.
- **Tilde (CA-128):** `test_alta_contrato_tipo_practicas_con_tilde_422` fija que `prácticas` (como dice el PDF) devuelve 422 y no altera los contratos del empleado. La spec acepta solo `practicas` y no normaliza variantes.
- **Un criterio nuevo:** CA-128, asociado a T-01. `tareas.md` sigue en 18 tareas y cubre CA-01 a CA-128.

---

## 📊 Resultados finales

```text
135 passed in 2.52s
Success: no issues found in 7 source files
```

| Métrica | Valor |
| --- | --- |
| Criterios de aceptación | 128 (CA-01 a CA-128) |
| Tareas | 18 (T-01 a T-18) |
| Tests | 135 |
| Warnings de pytest | 0 |
| Endpoints | 7 |
| Versiones de la spec | 1.0, 1.1, 1.2, 1.3, 1.4, 1.4.1, 1.4.2, 1.4.3, 1.4.4 |
| Errores de mypy | 0 |
| PRs mergeadas | 3 |

---

## 📁 Estructura final del proyecto

```text
├── AGENTS.md
├── CLAUDE.md
├── requirements.txt
├── historico.md              # este fichero
├── adr/
│   └── 0001-carga-validada-y-durabilidad-del-almacenamiento.md
├── docs/
│   ├── peticion_cliente.md   # entrada del cliente (no se modifica)
│   ├── spec.md               # arquitecto
│   └── tareas.md             # arquitecto
├── app/
│   ├── main.py               # app, lifespan y handler del 500
│   ├── models.py             # modelos Pydantic y enums
│   ├── storage.py            # carga validada y guardado atómico
│   └── routers/
│       ├── empleados.py
│       └── contratos.py
└── tests/
    ├── conftest.py           # JSON aislado por test
    ├── test_empleados.py
    └── test_contratos.py
```

---

## 📝 Warnings aceptados y propuestas futuras

- El recorte del `email` en la carga depende de un comportamiento documentado de pydantic y email-validator, y `requirements.txt` no fija versiones.
- Con tabuladores o saltos de línea laterales en el `email`, la API lo acepta y la carga lo rechaza.
- `mkstemp` crea el temporal con permisos 0600, que hereda `empleados.json` tras `os.replace`.
- `escribir` hace una copia profunda del estado en cada escritura, incluso en las rechazadas.
- Propuesta fuera de alcance: un retorno tipado para `storage.actualizar_empleado`, que hoy devuelve `Registro | str` y obliga a un `cast` en el router.
- Estilo: hay líneas de más de 79 caracteres. AGENTS.md no fija longitud y no hay linter configurado.

---

## 🚀 Comandos

```bash
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --reload   # http://127.0.0.1:8000/docs
.venv/bin/python -m pytest -v
.venv/bin/python -m mypy app
```
