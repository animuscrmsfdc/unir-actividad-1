# API de empleados y contratos laborales con FastAPI

API REST de un directorio de empleados de una empresa y los contratos laborales asociados a cada
uno, con persistencia en `empleados.json`. Proyecto con **SDD** (Spec-Driven
Development): la spec es la única fuente de verdad y el cambio entra siempre por la spec, nunca
por el código.

## Flujo de trabajo (SDD con subagentes)

```text
arquitecto -> [OK humano] -> tester -> [OK humano] -> desarrollador -> [OK humano] -> qa-tester -> [OK humano] -> /refactor
```

- **Cada paso lo valida el humano antes de avanzar al siguiente.** Un agente nunca invoca al
  siguiente por su cuenta.
- Si un requisito cambia: primero `docs/spec.md` (y `docs/tareas.md`), luego tests, luego código.
- Si un test o la spec parecen incorrectos, el agente que lo detecta **para y lo explica**; no lo
  arregla en una zona que no es suya.

### Zonas de escritura

| Agente         | Puede escribir en                                                       | Nunca toca                    |
| -------------- | ----------------------------------------------------------------------- | ----------------------------- |
| arquitecto     | `docs/spec.md`, `docs/tareas.md`, `requirements.txt`, esqueleto vacío   | `docs/peticion_cliente.md`    |
| tester         | `tests/`                                                                | `app/`, `docs/`               |
| desarrollador  | `app/` (y `requirements.txt` si hace falta una dependencia)             | `tests/`, `docs/`             |
| qa-tester      | nada (solo lectura, informe en la respuesta)                            | todo                          |
| refactorizador | `app/`                                                                  | `tests/`, `docs/`             |

`docs/peticion_cliente.md` es la entrada del cliente y no lo modifica nadie.

## Entorno - Stack

- Python 3.13 o 3.14.
- Todo se instala en el entorno virtual `.venv` del proyecto. **Nunca** con `pip` global ni `sudo`.
- Cada orden de shell que lanza un agente se ejecuta en una shell nueva, así que **no basta con activar el venv**: usa siempre el intérprete del venv por ruta.

| Sistema       | Intérprete del venv    | Activar (solo humano, en terminal interactiva) |
| ------------- | ---------------------- | ---------------------------------------------- |
| Linux / macOS | `.venv/bin/python`     | `source .venv/bin/activate`                    |
| Windows       | `.venv\Scripts\python` | `.venv\Scripts\activate`                       |

En los ejemplos de abajo se usa la ruta de Linux/macOS; en Windows sustitúyela.

```bash
python -m venv .venv   # crear el entorno (lo hace el humano)
.venv/bin/python -m pip install -r requirements.txt
```

### Dependencias

| Fichero            | Contenido                                                                                   |
| ------------------ | ------------------------------------------------------------------------------------------- |
| `requirements.txt` | `fastapi`, `uvicorn[standard]`, `pydantic`, `email-validator`, `pytest`, `httpx2`, `mypy` (sin versiones fijadas) |

No se añade ninguna dependencia que la spec no necesite. Si hace falta una nueva, se instala en
`.venv` y se añade a `requirements.txt` en el mismo cambio.

## Estructura del proyecto

```text
├── AGENTS.md
├── CLAUDE.md
├── requirements.txt
├── README.md                 # incluye el enlace al repositorio público, si existe
├── .claude/
│   ├── agents/               # arquitecto, tester, desarrollador, qa-tester, refactorizador
│   ├── commands/refactor.md
│   └── skills/               # spec-template, arquitectura-skill
├── docs/
│   ├── peticion_cliente.md   # entrada: lo que pide el cliente (no se modifica)
│   ├── spec.md               # salida del arquitecto
│   └── tareas.md             # salida del arquitecto
├── app/
│   ├── __init__.py
│   ├── main.py               # crea la app y registra routers
│   ├── models.py             # modelos Pydantic y enums
│   ├── storage.py            # carga y guardado contra empleados.json
│   └── routers/
│       ├── __init__.py
│       ├── empleados.py      # endpoints de empleados
│       └── contratos.py      # endpoints de contratos de un empleado
└── tests/
    ├── __init__.py
    ├── conftest.py           # fixtures compartidas (JSON aislado por test)
    ├── test_empleados.py
    └── test_contratos.py
```

## Comandos

| Acción          | Orden                                                                            |
| --------------- | -------------------------------------------------------------------------------- |
| Arrancar la API | `.venv/bin/python -m uvicorn app.main:app --reload` → http://127.0.0.1:8000/docs |
| Tests           | `.venv/bin/python -m pytest -v`                                                  |
| Comprobar tipos | `.venv/bin/python -m mypy app`                                                   |

Usa siempre `python -m pytest` (no `pytest` a secas): así la raíz del proyecto entra en el
`sys.path` y `import app` funciona sin configuración extra.

## Reglas generales

- Idioma: código (nombres) y documentación en español, sin tildes ni ñ en identificadores.
- Ante una ambigüedad en la petición del cliente, **no la resuelvas inventando**: anótala en
  `docs/spec.md` (sección de dudas abiertas) como duda y elige la opción más simple, indicando que
  es una suposición. Si hay un humano disponible, pregúntale antes.
- Cada criterio de aceptación tiene un ID estable `CA-xx` que se usa en `docs/tareas.md` y en los
  tests; nunca se reutiliza un ID eliminado.
- No modifiques un test para que pase. Si un test parece incorrecto, para y explícalo.
- No instales nada fuera de `.venv`.
- No hagas más de lo que pide la spec: ni base de datos, ni endpoints, ni autenticación extra. La
  única persistencia es `empleados.json` (carga al iniciar, guardado tras cada escritura).
- Los tests no deben tocar el `empleados.json` real: `conftest.py` redirige el almacenamiento a un fichero
  temporal y lo reinicia en cada test.
- Entrega: `actmod2_nombre_apellido.zip` con el proyecto, `requirements.txt` y `README.md`, sin
  `.venv`/`venv` ni `__pycache__`.
- Al terminar, cada agente devuelve un informe breve: qué ha creado o cambiado y el resultado de los tests si los ha ejecutado.

## Reglas de desarrollo (fase de desarrollo)

Aplican al **desarrollador**. El código sale deliberadamente "desnudo"; el tipado completo y la
documentación los añade después `/refactor` (fase de refactor). No se adelantan.

Solo las anotaciones de tipo **imprescindibles para que FastAPI y Pydantic funcionen**:

- campos de los modelos Pydantic (`nombre: str = Field(...)`);
- parámetros de los endpoints (path, query y body), porque FastAPI valida a partir de ellos.
- **Sin** anotación de retorno en ninguna función.
- **Sin** anotaciones en funciones auxiliares, en `storage.py` ni en variables.
- **Sin** docstrings ni comentarios explicativos.
- **Sin** `response_model`, **sin** `Annotated`, **sin** `Query()`/`Path()` explícitos.
- Código directo y legible; no inventes abstracciones que la spec no pida.

## Reglas de refactor (fase de refactor)

Aplican al **refactorizador** (`/refactor`), con los tests en verde antes y después:

- Se completa el tipado (anotaciones de retorno, funciones auxiliares, `storage.py`), `Annotated`
  con `Query()`/`Path()` y `response_model` en los endpoints.
- Docstrings breves en módulos, clases y funciones públicas.
- No cambia el comportamiento: no toca rutas, códigos de estado, mensajes ni la semántica de los
  modelos, y no modifica `tests/`.
- Criterio de salida: `pytest` igual que antes y `mypy app` sin errores.
- Salida de emergencia: si un cambio altera el comportamiento, rompe un test o revela que la spec
  es incorrecta, no se aplica. Se reporta como "propuesta fuera de alcance" y se resuelve por el
  flujo normal (arquitecto -> tester -> desarrollador), nunca editando `tests/` ni `docs/`.

## Subagentes

Definidos en `.claude/agents/`:

- **arquitecto** — lee `docs/peticion_cliente.md` y genera `docs/spec.md`, `docs/tareas.md`, `requirements.txt` y el esqueleto vacío.
- **tester** — lee `spec.md` y `tareas.md` y genera los tests con pytest; comprueba que todos fallan (fase roja).
- **desarrollador** — lee los tests del tester y genera el código que los pase al 100 %.
- **qa-tester** — auditoría de solo lectura (spec ↔ código, mypy, estilo); informe OK / KO / WARNING.
- **refactorizador** — aplica las reglas de refactor sin cambiar el comportamiento (lo lanza `/refactor`).
