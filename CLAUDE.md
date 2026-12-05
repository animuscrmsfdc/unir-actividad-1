@AGENTS.md

## Claude Code

- Proyecto: API de empleados y contratos laborales con persistencia en `empleados.json`. La petición del cliente es `docs/peticion_cliente.md`.

- Los subagentes están en `.claude/agents/`, la skill de spec y de esqueleto en `.claude/skills/` y el refactor en `/refactor`.
- Lanza un solo subagente del flujo cada vez y detente al terminar para que el humano valide su informe. No encadenes arquitecto -> tester -> desarrollador automáticamente.
- Usa siempre el intérprete `.venv/bin/python` por ruta; nunca `python`, `pip` ni `pytest` a secas.
- No modifiques `docs/peticion_cliente.md`.
