---
description: Refactoriza el código de app/ (tipado, Annotated, response_model y docstrings) sin cambiar el comportamiento
argument-hint: "[fichero o carpeta, por defecto app/]"
---

Delega esta tarea en el subagente `refactorizador`. No la hagas tú en el hilo principal.

Prerrequisito: los tests deben estar en verde. Si no lo están, no lances el subagente y avísame.

Alcance del refactor: $ARGUMENTS

Si el alcance está vacío, usa todo `app/`.

Cuando el subagente termine, muéstrame su informe tal cual: la tabla de cambios por fichero, el
resultado de pytest antes y después y la salida de mypy. No encadenes otros agentes: yo valido el
resultado (y puedo pedir después `qa-tester` en fase refactor).
