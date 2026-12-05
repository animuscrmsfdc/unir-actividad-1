# Employees and Labor Contracts API

Employee directory and labor contracts REST API built with FastAPI, as an exercise in **SDD
(Spec-Driven Development)** with a team of Claude Code subagents. Data is stored in
`empleados.json` (validated and loaded on startup, saved atomically after every write). There is no
authentication and no database.

Repository: https://github.com/animuscrmsfdc/unir-actividad-1

## Endpoints

| Method | Route                       | Description                                       |
| ------ | --------------------------- | ------------------------------------------------- |
| POST   | `/empleados`                | Create an employee (201)                          |
| GET    | `/empleados`                | List; filters `cargo` and `activo`                |
| GET    | `/empleados/{id}`           | Get one (404 if not found)                        |
| PUT    | `/empleados/{id}`           | Update (full replacement of the four fields)      |
| DELETE | `/empleados/{id}`           | Soft delete (`activo=false`, never removed)       |
| POST   | `/empleados/{id}/contratos` | Register a contract                               |
| GET    | `/empleados/{id}/contratos` | List contracts; filter `vencidos=true`            |

Roles (`cargo`): `desarrollador`, `analista`, `manager`, `soporte`. Contract types (`tipo`):
`indefinido`, `temporal`, `practicas`. Validation errors return the standard FastAPI 422. Example
requests are in [curl/empleados.sh](curl/empleados.sh).

## Getting started

Requires Python 3.13 or 3.14. Always use the venv interpreter by path.

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --reload   # http://127.0.0.1:8000/docs
.venv/bin/python -m pytest -v
.venv/bin/python -m mypy app
```

The data file path can be changed with the `EMPLEADOS_JSON` environment variable (default
`empleados.json` in the working directory). It is git-ignored. Tests never touch it: `conftest.py`
redirects storage to a temporary file.

## SDD workflow and agents

```text
arquitecto -> tester -> desarrollador -> qa-tester -> /refactor
```

A human validates each step before moving on. The spec ([docs/spec.md](docs/spec.md)) is the single
source of truth: changes enter through the spec, then the tests, and last the code.

| Agent | What it does | Writes to |
| ----- | ------------ | --------- |
| arquitecto (architect) | Reads `docs/peticion_cliente.md` and produces `spec.md`, `tareas.md`, `requirements.txt` and the empty skeleton | `docs/`, `requirements.txt` |
| tester | Writes the pytest tests and checks that all of them fail (red phase) | `tests/` |
| desarrollador (developer) | Implements the minimum needed for 100 % of the tests to pass, with minimal typing | `app/` |
| qa-tester | Read-only audit (spec vs code, mypy, style); OK / KO / WARNING report | nothing |
| refactorizador (refactorer) | Full typing, `Annotated`, `response_model` and docstrings without changing behavior (`/refactor`) | `app/` |

The `spec-template` skill (spec template and acceptance criteria) and `arquitectura-skill` (empty
skeleton) support the architect. All configuration lives in [AGENTS.md](AGENTS.md),
[CLAUDE.md](CLAUDE.md) and [.claude/](.claude/).

## The SDD process step by step

Each agent consumes the previous agent's output and produces the input of the next one. The
human reviews the result and approves it before the next agent starts; agents never call each
other.

| # | Agent | Reads | Produces | Done when |
| - | ----- | ----- | -------- | --------- |
| 1 | arquitecto | `docs/peticion_cliente.md` | `docs/spec.md`, `docs/tareas.md`, `requirements.txt`, empty skeleton (`app/`, `tests/__init__.py`) | Every requirement has a `CA-xx` criterion, every `CA` is covered by a task, open questions are listed |
| 2 | tester | `docs/spec.md`, `docs/tareas.md` | `tests/conftest.py`, `tests/test_empleados.py`, `tests/test_contratos.py` | At least one test per `CA-xx`, and all tests fail on an assertion (red phase) |
| 3 | desarrollador | `docs/`, `tests/` | Code in `app/` | 100 % of the tests pass and `mypy app` is clean, using the minimal-typing rules |
| 4 | qa-tester | spec, code and tests | An OK / KO / WARNING report (no files) | Every `CA` has an implementation and a passing test; no KO left |
| 5 | refactorizador | `app/`, spec | Typed, documented `app/` | Same tests green as before, `mypy app` clean, behavior unchanged |

Rules that hold the process together:

- **Changes enter through the spec.** If a requirement changes, go back to step 1 and repeat the
  chain; never patch the code or a test to match a new idea.
- **Doubts are recorded, not invented.** Agents write ambiguities in the spec as open questions
  with the simplest assumption, marked `(suposicion)`, and the human decides.
- **Agents stop instead of overreaching.** If a test or the spec looks wrong, or a refactor would
  change behavior, the agent reports it and the issue goes back through the normal flow.

## Context files: purpose and best practices

Instead of re-prompting an agent every time, these Markdown files carry the developer's intent
(what to build, how, in what order, and under which rules) in a form agents can read on every run.

| File | Purpose | Best practices |
| ---- | ------- | -------------- |
| [AGENTS.md](AGENTS.md) | Tool-agnostic rules for any AI coding assistant: stack, commands, structure, conventions, write zones and phase rules. | Keep it short and factual; document exact commands (always `.venv/bin/python`); state what agents must **not** do; one source of truth, never duplicated in other files. |
| [CLAUDE.md](CLAUDE.md) | Project context loaded by Claude Code at session start. Here it imports `AGENTS.md` (`@AGENTS.md`) and adds only Claude-specific rules. | Import shared rules instead of copying them; keep only Claude-specific items (where agents and skills live, "one subagent at a time"); avoid long prose, since it consumes context on every session. |
| [.claude/agents/](.claude/agents/) | One file per subagent: role, allowed tools and system prompt. | Single responsibility per agent; grant the minimum `tools`; write a precise `description` (it drives delegation); name the paths it may write and when it must stop and report. |
| [.claude/commands/](.claude/commands/) | Slash commands such as `/refactor`: a reusable prompt triggered by the human. | Declare prerequisites (tests green), delegate to the right subagent, keep it thin. |
| [.claude/skills/](.claude/skills/) (`SKILL.md`) | Reusable capabilities (`spec-template`, `arquitectura-skill`) loaded on demand instead of repeating instructions in every prompt. | One skill, one job; a `description` that says clearly when to use it; keep templates and checklists inside the skill, not in `AGENTS.md`. |
| [.claude/settings.json](.claude/settings.json) and [.claude/hooks/](.claude/hooks/) | Permission denials and a `PreToolUse` hook that blocks access to environment files with secrets. | Enforce secrets rules with the harness, not with prose; keep hooks small and auditable. |
| [.claude/python-security-rules.md](.claude/python-security-rules.md) | Security rules for Python code. | Keep them concrete and checkable by the qa-tester. |

General rules for all of them: version them with the code, review them like code, keep them
coherent with each other (a stale reference to a missing agent or section breaks the flow), and
put each rule in exactly one place.

## Who can edit what

Each agent has a write zone. Two layers enforce it:

- **Tools:** each agent definition in [.claude/agents/](.claude/agents/) only grants the tools it
  needs. For example `qa-tester` has no `Write` or `Edit`, the `arquitecto` has no `Bash`, and the
  `refactorizador` has no `Write`.
- **Instructions:** [AGENTS.md](AGENTS.md) and each agent's prompt name the paths it may write.
  Tools cannot restrict by folder, so this layer relies on the agent following the rules; the
  `qa-tester` checks it with `git diff` when a git repository is available.

| Agent | May write | Must never touch |
| ----- | --------- | ---------------- |
| arquitecto | `docs/spec.md`, `docs/tareas.md`, `requirements.txt`, the empty skeleton | `docs/peticion_cliente.md`, tests, logic in `app/` |
| tester | `tests/` | `app/`, `docs/` |
| desarrollador | `app/` (and `requirements.txt` for a new dependency) | `tests/`, `docs/` |
| qa-tester | nothing (read-only) | everything |
| refactorizador | `app/` | `tests/`, `docs/` |

The point of the separation is that each file has one owner. The agent that writes the code cannot
rewrite the tests that judge it, and nobody but the architect can change what "correct" means.

## The `docs/` folder

| File | Purpose | Owner |
| ---- | ------- | ----- |
| [peticion_cliente.md](docs/peticion_cliente.md) | The client's request in their own words: the input of the whole process. Never modified. | The client (read-only for all agents) |
| [spec.md](docs/spec.md) | The single source of truth for **behavior**: data models, enums, endpoint contract (routes, methods, status codes, exact error bodies), business rules (`RN-xx`), acceptance criteria (`CA-xx`), open questions and assumptions, and the change history. Tests are derived from it and QA audits against it. | arquitecto |
| [tareas.md](docs/tareas.md) | The ordered implementation plan (`T-01`, `T-02`, ...): what each task does, which files it touches, which `CA-xx` it covers and how to tell it is done. The developer follows it in order. | arquitecto |

Best practices for `docs/`:

- **Spec first.** Any behavior change goes to `spec.md` (and `tareas.md`) before tests or code.
- **Describe behavior, not implementation.** `spec.md` defines *what* (contracts, rules, `CA-xx`);
  `tareas.md` defines *how and in what order* (the plan and task breakdown).
- **Stable, testable IDs.** Every `CA-xx` is verifiable and never reused; each one maps to a task
  and at least one test.
- **Record doubts.** Open questions and assumptions live in the spec, not in anyone's head.
- **Single owner.** Only the architect edits `spec.md` and `tareas.md`; nobody edits
  `peticion_cliente.md`.

In short: `peticion_cliente.md` says what the client wants, `spec.md` says exactly what the system
must do, and `tareas.md` says in which order to build it. The full development log is in
[historico.md](historico.md) and the storage design decision is in
[adr/](adr/0001-carga-validada-y-durabilidad-del-almacenamiento.md).

## Project layout

```text
app/            main.py, models.py, storage.py, routers/empleados.py, routers/contratos.py
tests/          conftest.py, test_empleados.py, test_contratos.py
docs/           peticion_cliente.md, spec.md, tareas.md
adr/            architecture decision records
curl/           empleados.sh
.claude/        agents, commands, skills, hooks, settings
```

## Lessons learned

- **The spec rules.** Acceptance criteria `CA-xx` with stable IDs link spec, tasks and tests. When a
  requirement changed, the spec was changed first.
- **Ambiguity: record it, don't invent.** A subagent cannot ask questions, so it records the doubt
  with the simplest assumption and marks it `(suposicion)`. The human decides afterwards.
- **Each agent has its own write zone.** The tester never touches `app/`, the developer never
  touches `tests/` or `docs/`. If a test or the spec looks wrong, the agent stops and explains it;
  it never "fixes" a test to make it pass.
- **The red phase must fail on an assertion**, not on an `ImportError`. That is why there is an
  importable empty skeleton and a `storage.reset()` to isolate the tests.
- **Style rules depend on the phase.** The developer writes deliberately "bare" code and the
  refactorer completes it. QA has to know which phase it is in, or it will flag correct code as an
  error.
- **Refactoring is not changing behavior.** If a change (for example `response_model`) breaks a
  test or alters a response, it is not applied: it is returned as an out-of-scope proposal and
  resolved through the normal flow.
- **An independent QA finds what the rest takes for granted.** Its findings on loading and saving
  `empleados.json` led to a hardening cycle (spec v1.4 to v1.4.3): the file is fully validated on
  load, an invalid file stops startup without being overwritten, saving is atomic and durable
  (`os.fsync` + `os.replace`), and a failed save rolls back memory.
- **Keep the configuration coherent.** Review `AGENTS.md`, agents, commands and skills as a whole:
  a stale reference to a missing agent or section breaks the flow.
- **Reproducible environment.** Every agent shell command runs in a fresh shell: always use
  `.venv/bin/python` by path, never a global `pip` or `python`.

## Delivery

`actmod2_nombre_apellido.zip` containing the project, `requirements.txt` and `README.md`, without
`.venv` or `__pycache__`.
