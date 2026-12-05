# Python Security Rules

Security rules that apply to all Python code in this project (based on OWASP Top 10, OWASP ASVS,
CWE Top 25, SEI CERT Python and the Bandit rule set). Each rule states the risk and the safe
alternative. Rules tagged **[FastAPI]** apply to the API layer.

Severity convention: **MUST** = mandatory, **SHOULD** = recommended unless justified.

Snippet convention: `# WRONG` marks the insecure pattern, `# CORRECT` marks the safe one.

## 1. Untrusted input and validation

- MUST treat all external data as untrusted: body, query, path, headers, cookies, files,
  environment variables, third-party API responses and database content.
- MUST validate type, range, length and format at the boundary with Pydantic (`Field(min_length=, max_length=, ge=, le=, pattern=)`). **[FastAPI]**
- MUST prefer allowlists over blocklists.
- MUST limit the size of bodies, lists, strings and nesting depth to prevent resource exhaustion. **[FastAPI]**
- MUST reject unknown fields in input models (`model_config = ConfigDict(extra="forbid")`) to prevent mass assignment. **[FastAPI]**
- MUST normalize (Unicode NFC, trim) before validating and comparing; never validate and then transform.
- SHOULD use `Enum`/`Literal` for closed domain values (e.g. cargo, tipo de contrato).
- MUST NOT trust client-side validation or headers such as `Content-Type` without checking.

```python
# WRONG: no limits, unknown fields accepted
class Empleado(BaseModel):
    nombre: str
    email: str
    salario_anual: float

# CORRECT: bounded, typed, unknown fields rejected
class Empleado(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str = Field(min_length=2, max_length=100)
    email: EmailStr
    salario_anual: float = Field(gt=0, le=10_000_000)
    cargo: Cargo
```

## 2. Injection

### 2.1 Dynamic code execution (CWE-94, CWE-95)

- MUST NOT use `eval()`, `exec()` or `compile()` on external data.
- MUST NOT use `__import__`, `importlib.import_module`, `getattr`/`setattr` with names coming from external input without an allowlist.
- MUST NOT build code, templates or expressions by concatenating strings with external data.
- SHOULD use `ast.literal_eval` only for simple literals and with a size limit.

```python
# WRONG
resultado = eval(request.query_params["formula"])
handler = getattr(modulo, request.query_params["accion"])()

# CORRECT
import ast
valor = ast.literal_eval(texto) if len(texto) <= 1000 else None

ACCIONES = {"listar": listar, "contar": contar}
handler = ACCIONES.get(accion)
if handler is None:
    raise HTTPException(status_code=400, detail="Accion no valida")
handler()
```

### 2.2 Command injection (CWE-78)

- MUST NOT use `os.system`, `os.popen`, or `subprocess` with `shell=True`.
- MUST use `subprocess.run([...], shell=False, check=True, timeout=N)` with an argument list.
- MUST validate any externally supplied argument against an allowlist; use `--` to separate options from positional arguments.
- MUST use absolute paths to executables or `shutil.which` with a controlled `PATH`.
- MUST NOT pass the full environment to child processes; build an explicit minimal `env`.

```python
# WRONG: attacker sends nombre = "x; rm -rf /"
os.system(f"ping -c 1 {host}")
subprocess.run(f"convert {fichero} out.png", shell=True)

# CORRECT
subprocess.run(
    ["/usr/bin/ping", "-c", "1", "--", host],
    shell=False, check=True, timeout=5,
    env={"PATH": "/usr/bin"},
)
```

### 2.3 SQL / NoSQL injection (CWE-89)

- MUST use parameterized queries or an ORM (`cursor.execute(sql, params)`, SQLAlchemy `text()` with `bindparams`).
- MUST NOT build SQL with f-strings, `%`, `.format()` or concatenation.
- MUST validate dynamic identifiers (table/column names, `ORDER BY`) against an allowlist, because they cannot be parameterized.
- MUST apply least privilege to the database account (no DDL, no superuser).
- MUST NOT pass client-supplied dicts directly into NoSQL query operators (`$where`, `$ne`, etc.).

```python
# WRONG: nombre = "' OR '1'='1"
cursor.execute(f"SELECT * FROM empleados WHERE nombre = '{nombre}'")
cursor.execute("SELECT * FROM empleados WHERE id = %s" % empleado_id)

# CORRECT
cursor.execute("SELECT * FROM empleados WHERE nombre = ?", (nombre,))

COLUMNAS_ORDEN = {"nombre", "email"}
if orden not in COLUMNAS_ORDEN:
    raise HTTPException(status_code=422, detail="Orden no valido")
cursor.execute(f"SELECT * FROM empleados ORDER BY {orden}")
```

```text
# WRONG (NoSQL): client sends {"usuario": "admin", "password": {"$ne": null}}
coleccion.find_one(request_json)

# CORRECT: force scalar types through a Pydantic model
coleccion.find_one({"usuario": datos.usuario, "password_hash": hash_calculado})
```

### 2.4 Other injections

- MUST escape output according to context (HTML, JS, URL, CSV) to prevent XSS (CWE-79); use Jinja2 autoescape (`select_autoescape`) and NEVER `|safe` or `Markup()` on external data.
- MUST strip `\r\n` from values going into HTTP headers, logs and emails (header/log/CRLF injection, CWE-93/117).
- MUST neutralize leading `=`, `+`, `-`, `@` when exporting to CSV/Excel (CSV injection).
- MUST escape LDAP filters (`escape_filter_chars` from `ldap3`) (CWE-90).
- MUST use `defusedxml` instead of `xml.etree`, `xml.dom`, `xml.sax`, `lxml` defaults, to prevent XXE and billion laughs (CWE-611, CWE-776).
- MUST NOT use external data as the source of a template (SSTI, CWE-1336); use `jinja2.sandbox.SandboxedEnvironment` if unavoidable.
- MUST NOT use `re` with catastrophic-backtracking patterns on external input (ReDoS, CWE-1333); limit length before matching and prefer `re.fullmatch` with simple patterns.

```python
# WRONG: XSS, SSTI, XXE, CRLF, ReDoS
return HTMLResponse(f"<h1>Hola {nombre}</h1>")
Template(request.query_params["plantilla"]).render()
xml.etree.ElementTree.fromstring(cuerpo)
response.headers["X-Origen"] = valor_cliente
re.match(r"^(a+)+$", entrada)

# CORRECT
from html import escape
from defusedxml import ElementTree
return HTMLResponse(f"<h1>Hola {escape(nombre)}</h1>")
env = jinja2.Environment(autoescape=jinja2.select_autoescape())
env.get_template("saludo.html").render(nombre=nombre)
ElementTree.fromstring(cuerpo)
response.headers["X-Origen"] = valor_cliente.replace("\r", "").replace("\n", "")
if len(entrada) <= 64 and re.fullmatch(r"a{1,64}", entrada): ...
```

```python
# WRONG: CSV injection (cell "=HYPERLINK(...)" runs in Excel)
writer.writerow([empleado.nombre])

# CORRECT
def celda_segura(valor):
    return "'" + valor if valor[:1] in ("=", "+", "-", "@") else valor
writer.writerow([celda_segura(empleado.nombre)])
```

## 3. Deserialization and data formats (CWE-502)

- MUST NOT use `pickle`, `cPickle`, `dill`, `cloudpickle`, `shelve`, `marshal` with untrusted data.
- MUST NOT use `yaml.load()`; always use `yaml.safe_load()` (or `SafeLoader`).
- MUST NOT use `jsonpickle`, `pandas.read_pickle`, `torch.load` (without `weights_only=True`), `numpy.load(allow_pickle=True)` on external data.
- SHOULD use JSON with schema validation (Pydantic) as the interchange format.
- MUST sign with HMAC (SHA-256 or stronger) any serialized data travelling over an untrusted channel and verify with `hmac.compare_digest`.
- MUST limit the size of anything being deserialized (zip bombs, huge JSON).

```python
# WRONG: remote code execution
datos = pickle.loads(cuerpo)
config = yaml.load(texto)
modelo = torch.load("modelo.pt")

# CORRECT
datos = Empleado.model_validate_json(cuerpo)
config = yaml.safe_load(texto)
modelo = torch.load("modelo.pt", weights_only=True)
```

## 4. Cryptography

- MUST use SHA-256 as a minimum for integrity/hash; MUST NOT use MD5 or SHA-1 in security contexts (if unavoidable for non-cryptographic compatibility: `hashlib.md5(..., usedforsecurity=False)` and document it).
- MUST NOT roll your own crypto or use obsolete algorithms: DES, 3DES, RC4, Blowfish, ECB, RSA < 2048 bits, curves < 224 bits.
- MUST use the `cryptography` library (high-level primitives: `Fernet`, `AESGCM`, `ChaCha20Poly1305`); avoid `pycrypto` (abandoned). Prefer authenticated encryption (AEAD).
- MUST generate keys, tokens, nonces, salts and session IDs with `secrets` (`secrets.token_urlsafe`, `secrets.token_bytes`) or `os.urandom`; MUST NOT use `random` for anything security-related.
- MUST NOT reuse nonces/IVs with the same key; generate a new one per encryption.
- MUST compare secrets, tokens and MACs with `hmac.compare_digest` (constant time), never with `==`.
- MUST use TLS 1.2+ and certificate verification in every client; MUST NOT use `verify=False`, `ssl._create_unverified_context()`, `CERT_NONE` or `check_hostname=False`.
- MUST use `ssl.create_default_context()` as the base for TLS contexts.
- SHOULD plan key rotation and use separate keys per purpose.

```python
# WRONG
hashlib.md5(dato).hexdigest()
token = str(random.randint(0, 999999))
if token_recibido == token_esperado: ...
requests.get(url, verify=False)
cipher = AES.new(clave, AES.MODE_ECB)

# CORRECT
hashlib.sha256(dato).hexdigest()
token = secrets.token_urlsafe(32)
if hmac.compare_digest(token_recibido, token_esperado): ...
requests.get(url, timeout=5)
aesgcm = AESGCM(clave)
nonce = os.urandom(12)
cifrado = aesgcm.encrypt(nonce, texto, datos_asociados)
```

## 5. Passwords and authentication

- MUST store passwords with a slow, salted KDF: `argon2-cffi` (preferred), `bcrypt`, or `scrypt`/`PBKDF2-HMAC-SHA256` with ≥ 600,000 iterations. MUST NOT use fast hashes (plain SHA-256) or reversible encryption.
- MUST NOT store, log or return passwords in clear text.
- MUST apply rate limiting / progressive lockout and generic error messages (do not reveal whether the user exists).
- MUST enforce a reasonable password policy (minimum length ≥ 12, check against breached-password lists) and support MFA where applicable.
- MUST validate JWTs: algorithm fixed on the server (`algorithms=["RS256"]` or `["HS256"]`, never `none`), `exp`, `nbf`, `iss`, `aud`; MUST NOT accept the algorithm indicated by the token.
- MUST use long, secret signing keys (≥ 256 bits); short-lived access tokens with rotated, revocable refresh tokens.
- MUST regenerate the session ID after login and destroy it on logout.
- MUST NOT send credentials or tokens in the query string.

```python
# WRONG
hash_pw = hashlib.sha256(password.encode()).hexdigest()
datos = jwt.decode(token, options={"verify_signature": False})
datos = jwt.decode(token, clave, algorithms=jwt.get_unverified_header(token)["alg"])
raise HTTPException(404, "El usuario no existe")

# CORRECT
from argon2 import PasswordHasher
ph = PasswordHasher()
hash_pw = ph.hash(password)
ph.verify(hash_pw, password_recibida)

datos = jwt.decode(token, clave_publica, algorithms=["RS256"],
                   audience="empleados-api", issuer="auth.ejemplo.com",
                   options={"require": ["exp", "iss", "aud"]})
raise HTTPException(401, "Credenciales no validas")
```

```text
# WRONG: credentials in the URL (end up in logs, history and proxies)
curl "https://api.ejemplo.com/empleados?token=abc123"

# CORRECT
curl -H "Authorization: Bearer $TOKEN" https://api.ejemplo.com/empleados
```

## 6. Authorization and access control

- MUST check authorization on the server for **every** endpoint and **every** object (avoid IDOR/BOLA, CWE-639): verify the user has rights over the specific resource, not just that they are authenticated.
- MUST deny by default; public endpoints are an explicit exception. **[FastAPI]**
- MUST apply least privilege to roles, scopes, service accounts, tokens and file permissions.
- MUST centralize authorization (FastAPI `Depends`, decorators) instead of repeating ad hoc checks. **[FastAPI]**
- MUST NOT trust role, `user_id` or `is_admin` fields sent by the client.
- MUST separate the input model from the internal/persisted model to prevent mass assignment (CWE-915).

```python
# WRONG: any authenticated user reads any order (IDOR); role taken from body
@router.get("/pedidos/{pedido_id}")
def leer(pedido_id: int, usuario=Depends(usuario_actual)):
    return storage.pedidos[pedido_id]

@router.post("/usuarios")
def crear(datos: dict):
    storage.usuarios.append(datos)

# CORRECT
@router.get("/pedidos/{pedido_id}")
def leer(pedido_id: int, usuario=Depends(usuario_actual)):
    pedido = storage.pedidos.get(pedido_id)
    if pedido is None or pedido.usuario_id != usuario.id:
        raise HTTPException(status_code=404, detail="No encontrado")
    return pedido

def requiere_rol(rol):
    def dependencia(usuario=Depends(usuario_actual)):
        if rol not in usuario.roles:
            raise HTTPException(status_code=403, detail="Prohibido")
        return usuario
    return dependencia

@router.delete("/empleados/{empleado_id}", dependencies=[Depends(requiere_rol("admin"))])
def borrar(empleado_id: int): ...
```

## 7. Secrets and configuration

- MUST NOT include secrets (passwords, API keys, tokens, private keys, connection strings) in code, tests, logs, examples or version control.
- MUST load secrets from environment variables or a secrets manager (Vault, AWS/GCP/Azure Secret Manager); validate their presence at startup and fail if missing.
- MUST keep environment-variable files, `*.pem`, `*.key` and `credentials*` in `.gitignore`, and never read them from agents or tools.
- MUST use `pydantic-settings` for typed configuration; default values NEVER contain real secrets.
- MUST rotate any exposed secret immediately; deleting it from history is not enough.
- MUST NOT leave `debug=True`, `reload=True`, `/docs` routes with sensitive data or verbose traces in production. **[FastAPI]**
- SHOULD run a secrets scanner (`gitleaks`, `detect-secrets`, `trufflehog`) in pre-commit and CI.

```python
# WRONG
API_KEY = "sk-live-9f8a7b6c5d4e"
DB_URL = "postgresql://admin:Pa55w0rd@db.interno:5432/empleados"

# CORRECT
from pydantic_settings import BaseSettings

class Ajustes(BaseSettings):
    api_key: str
    db_url: str

ajustes = Ajustes()
```

```text
# WRONG
git add -A && git commit -m "config"

# CORRECT: scan staged changes first and keep secret files ignored
gitleaks protect --staged
git check-ignore -v <secret-file>
```

## 8. Error handling and logging

- MUST NOT expose stack traces, internal paths, versions, SQL queries or system details in client responses; return generic messages and correct HTTP codes. **[FastAPI]**
- MUST record full detail only in the server log, with a correlation ID.
- MUST NOT log passwords, tokens, keys, card numbers, personal data or full request bodies; mask or exclude those fields.
- MUST sanitize external data before logging (log injection: strip `\r`, `\n`).
- MUST log security events: successful/failed login, permission changes, access denials, repeated validation errors.
- MUST NOT use bare `except:` or `except Exception: pass`; catch specific exceptions and fail closed.
- MUST NOT use `assert` for security or input validation: it is stripped by `python -O` (CWE-617).
- SHOULD install a global exception handler that prevents information leakage. **[FastAPI]**

```python
# WRONG
try:
    guardar(empleado)
except Exception as e:
    return {"error": str(e), "traza": traceback.format_exc()}

assert usuario.es_admin
logger.info(f"Login con password={password} usuario={nombre}")

# CORRECT
logger = logging.getLogger(__name__)

try:
    guardar(empleado)
except ErrorAlmacenamiento:
    logger.exception("Fallo al guardar empleado", extra={"correlacion": correlacion_id})
    raise HTTPException(status_code=500, detail="Error interno")

if not usuario.es_admin:
    raise HTTPException(status_code=403, detail="Prohibido")
logger.info("Login usuario=%s", nombre.replace("\n", "").replace("\r", ""))
```

## 9. Files, paths and file system

- MUST prevent path traversal (CWE-22): resolve with `Path(...).resolve()` and check the result stays inside the base directory (`resolved.is_relative_to(base)`); reject `..`, absolute paths and null bytes.
- MUST NOT use client-supplied file names directly; generate your own names (UUID) and keep the original only as sanitized metadata.
- MUST validate uploads: maximum size, extension allowlist, real type by content (magic bytes), and store them outside the served directory. **[FastAPI]**
- MUST NOT use `tempfile.mktemp()` (race condition); use `tempfile.NamedTemporaryFile`, `mkstemp` or `TemporaryDirectory`.
- MUST create sensitive files with restrictive permissions (`os.open(..., 0o600)`) and avoid TOCTOU (check and use in a single operation, `O_EXCL`).
- MUST extract archives (`zipfile`, `tarfile`) validating each member (no absolute paths, no `..`, no symlinks outside the target) and with total size and compression-ratio limits (zip slip, zip bomb). On Python ≥ 3.12 use `tarfile.extractall(filter="data")`.
- MUST NOT follow untrusted symlinks when writing/deleting.
- MUST open files with a context manager (`with open(...)`) and close descriptors.

```python
# WRONG: nombre = "../../etc/passwd"
ruta = BASE / nombre
return FileResponse(ruta)

ruta_temporal = tempfile.mktemp()
zipfile.ZipFile(fichero).extractall(destino)

# CORRECT
BASE = Path("/srv/ficheros").resolve()
ruta = (BASE / nombre).resolve()
if not ruta.is_relative_to(BASE) or not ruta.is_file():
    raise HTTPException(status_code=404, detail="No encontrado")
return FileResponse(ruta)

with tempfile.TemporaryDirectory() as tmp: ...

fd = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)

with zipfile.ZipFile(fichero) as z:
    for miembro in z.infolist():
        destino_final = (destino / miembro.filename).resolve()
        if not destino_final.is_relative_to(destino.resolve()):
            raise ValueError("Ruta no permitida en el zip")
    z.extractall(destino)
```

```python
# WRONG: trusts client name and size
contenido = await fichero.read()
(UPLOADS / fichero.filename).write_bytes(contenido)

# CORRECT
MAX_BYTES = 2 * 1024 * 1024
contenido = await fichero.read(MAX_BYTES + 1)
if len(contenido) > MAX_BYTES or not contenido.startswith(b"\x89PNG\r\n\x1a\n"):
    raise HTTPException(status_code=422, detail="Fichero no valido")
(UPLOADS / f"{uuid.uuid4()}.png").write_bytes(contenido)
```

## 10. Network, HTTP and SSRF

- MUST set a `timeout` on all network calls (`requests`, `httpx`, `urllib`, sockets); without one there is a DoS risk.
- MUST prevent SSRF (CWE-918): never fetch user-supplied URLs without validating scheme (`https` only), host against an allowlist, and blocking private, loopback, link-local and cloud metadata IPs (`169.254.169.254`); resolve DNS and validate the final IP; disable or validate redirects.
- MUST NOT use `urllib.request.urlopen` with arbitrary schemes (`file://`, `ftp://`); restrict to `http(s)`.
- MUST validate redirects (open redirect, CWE-601): use an allowlist of destinations or relative paths.
- MUST NOT disable TLS verification or use `http://` for sensitive data.
- MUST limit the size of downloaded/read responses (`stream=True` and a byte cap).
- SHOULD use reusable sessions with a bounded retry policy and backoff.

```python
# WRONG: url = "http://169.254.169.254/latest/meta-data/"
respuesta = requests.get(url)
return RedirectResponse(request.query_params["next"])

# CORRECT
import ipaddress, socket
from urllib.parse import urlparse

HOSTS_PERMITIDOS = {"api.proveedor.com"}

def url_permitida(url):
    p = urlparse(url)
    if p.scheme != "https" or p.hostname not in HOSTS_PERMITIDOS:
        return False
    ip = ipaddress.ip_address(socket.gethostbyname(p.hostname))
    return not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved)

if not url_permitida(url):
    raise HTTPException(status_code=400, detail="URL no permitida")
respuesta = requests.get(url, timeout=5, allow_redirects=False, stream=True)

DESTINOS = {"/inicio", "/empleados"}
destino = next if next in DESTINOS else "/inicio"
return RedirectResponse(destino)
```

## 11. Web API (FastAPI / Starlette) **[FastAPI]**

- MUST configure CORS with explicit origins; MUST NOT use `allow_origins=["*"]` together with `allow_credentials=True`; restrict methods and headers.
- MUST add security headers: `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `Content-Security-Policy`, `X-Frame-Options`/`frame-ancestors`, `Referrer-Policy`, `Cache-Control: no-store` on sensitive responses.
- MUST protect against CSRF when using session cookies: cookies with `Secure`, `HttpOnly`, `SameSite=Lax|Strict` and an anti-CSRF token on state-changing operations.
- MUST apply rate limiting and payload limits (e.g. `slowapi`, reverse proxy) to mitigate brute force and DoS.
- MUST apply pagination with a maximum cap (`limit` ≤ N) on listings to prevent excessive resource consumption (API4:2023).
- MUST use `TrustedHostMiddleware` and run behind a TLS proxy; `uvicorn --proxy-headers` only with a restricted `--forwarded-allow-ips`.
- MUST use HTTP verbs with their proper semantics (GET without side effects) and return correct codes (401, 403, 404, 409, 422, 429).
- MUST return only the necessary fields (`response_model`) so internal or sensitive attributes do not leak (excessive data exposure).
- SHOULD disable `/docs`, `/redoc` and `/openapi.json` in production or protect them with authentication.
- SHOULD version the API and keep an endpoint inventory (avoid forgotten endpoints, API9:2023).
- MUST NOT reflect input in HTML responses without escaping.

```python
# WRONG
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@router.get("/empleados")
def listar(limit: int = 10_000_000): ...

@router.get("/usuarios/{usuario_id}")
def usuario(usuario_id: int):
    return storage.usuarios[usuario_id]

# CORRECT
app.add_middleware(CORSMiddleware, allow_origins=["https://intranet.ejemplo.com"],
                   allow_credentials=True, allow_methods=["GET", "POST"],
                   allow_headers=["Authorization", "Content-Type"])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["api.ejemplo.com"])

@router.get("/empleados")
def listar(limit: int = Query(default=20, ge=1, le=100), offset: int = Query(default=0, ge=0)): ...

@router.get("/usuarios/{usuario_id}", response_model=UsuarioPublico)
def usuario(usuario_id: int): ...

@app.middleware("http")
async def cabeceras_seguridad(request, call_next):
    respuesta = await call_next(request)
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    respuesta.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    respuesta.headers["Referrer-Policy"] = "no-referrer"
    return respuesta

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
```

```text
# WRONG: exposes the app to the whole network, trusts any proxy header
uvicorn app.main:app --host 0.0.0.0 --reload --proxy-headers --forwarded-allow-ips="*"

# CORRECT (development)
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --reload

# CORRECT (production, behind a TLS proxy)
.venv/bin/python -m uvicorn app.main:app --proxy-headers --forwarded-allow-ips="10.0.0.5"
```

## 12. Concurrency and resources

- MUST protect shared state (e.g. an in-memory store) with locks or safe structures to avoid race conditions (CWE-362); in `async` code, do not mix blocking calls inside coroutines (use `run_in_executor`/`anyio.to_thread`).
- MUST NOT use mutable globals for user or request data (cross-request leakage).
- MUST limit threads, processes, connections, memory and execution time; use timeouts and cancellation.
- MUST release resources (connections, files, sockets) with `with` / `async with` / `finally`.
- MUST NOT use `multiprocessing` with `pickle` on external data.
- SHOULD use `asyncio.timeout()` / `asyncio.wait_for` on external operations.

```python
# WRONG: check-then-act race; blocking call inside a coroutine
if empleado_id not in empleados:
    empleados[empleado_id] = nuevo

@router.get("/lento")
async def lento():
    time.sleep(10)
    datos = requests.get(url).json()

actual_usuario = {}

# CORRECT
cerrojo = threading.Lock()
with cerrojo:
    if empleado_id in empleados:
        raise HTTPException(status_code=409, detail="Ya existe")
    empleados[empleado_id] = nuevo

@router.get("/lento")
async def lento():
    async with httpx.AsyncClient(timeout=5) as cliente:
        respuesta = await cliente.get(url)
    return respuesta.json()

async with asyncio.timeout(5):
    await operacion_externa()
```

## 13. Supply chain and dependencies

- MUST install dependencies only inside `.venv` and from a trusted index; never with `sudo` or global `pip`.
- MUST NOT install packages that are not in `requirements.txt` without adding them in the same change.
- MUST verify the exact package name before adding it (typosquatting, dependency confusion); MUST NOT use `--extra-index-url` for internal packages; prefer a single `--index-url`.
- MUST pin versions and hashes in deployments (`pip-compile --generate-hashes`, `pip install --require-hashes`) and keep a lockfile.
- MUST audit dependencies periodically and in CI: `pip-audit`, `safety` or Dependabot/Renovate; update on known CVEs.
- SHOULD minimize dependencies and review maintenance, licenses and reputation before adopting them.
- SHOULD generate an SBOM (CycloneDX) on delivery.
- MUST NOT run `curl | sh` or install scripts of unverified origin.
- MUST NOT import modules from user-controlled paths or modify `sys.path` with external data.

```text
# WRONG
sudo pip install fastapi
pip install requets                                  # typosquat of "requests"
pip install --extra-index-url https://idx.ejemplo.com paquete-interno
curl -sSL https://sitio.ejemplo.com/instalar.sh | sh

# CORRECT
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip_audit -r requirements.txt
.venv/bin/python -m pip install --require-hashes -r requirements.lock
```

```python
# WRONG
sys.path.insert(0, request.query_params["plugin_dir"])

# CORRECT: load only known modules
PLUGINS = {"csv": app.plugins.csv, "json": app.plugins.json}
plugin = PLUGINS[nombre]
```

## 14. Sensitive data and privacy

- MUST classify data (public, internal, personal, secret) and apply matching controls.
- MUST encrypt sensitive data in transit (TLS) and at rest where applicable.
- MUST minimize collected data and retention; comply with GDPR when personal data is involved.
- MUST NOT include real or production data in tests, fixtures or examples; use synthetic data.
- MUST NOT put sensitive data in URLs, file names, error messages or headers.
- SHOULD avoid keeping secrets in globals and logs longer than needed.

```python
# WRONG: personal data in the URL and in a fixture
GET /clientes/12345678Z/tarjeta/4111111111111111
cliente = {"dni": "12345678Z", "email": "persona.real@empresa.com"}

# CORRECT
POST /clientes/consulta   (identifier in the body, over TLS)
cliente = {"dni": "00000000T", "email": "usuario@ejemplo.invalid"}
```

## 15. Python-specific and environment

- MUST use only supported Python versions (3.11+).
- MUST NOT use `ctypes`/`cffi` on external data or load native libraries from user paths.
- MUST NOT modify `sys.modules` or `builtins`, nor monkeypatch in production based on external data.
- MUST NOT use `os.chmod(..., 0o777)` or world-writable permissions.
- MUST NOT bind servers to `0.0.0.0` by default in development; use `127.0.0.1` unless needed (CWE-605 / Bandit B104).
- MUST NOT rely on `__debug__`, `assert` or type annotations as a runtime security mechanism.
- MUST NOT use predictable paths in `/tmp` for sensitive data.
- MUST NOT use `ftplib`, `poplib`, `imaplib`, `smtplib` without TLS (`FTP_TLS`, `starttls()`, `SMTP_SSL`); avoid `telnetlib` (obsolete).
- SHOULD run the application in a container as an unprivileged (non-root) user, with a read-only file system when possible.

```python
# WRONG
os.chmod(ruta, 0o777)
uvicorn.run(app, host="0.0.0.0")
ftp = ftplib.FTP(servidor)
smtp = smtplib.SMTP(servidor, 25)
open("/tmp/token.txt", "w").write(token)

# CORRECT
os.chmod(ruta, 0o600)
uvicorn.run(app, host="127.0.0.1")
ftp = ftplib.FTP_TLS(servidor); ftp.prot_p()
smtp = smtplib.SMTP(servidor, 587); smtp.starttls(context=ssl.create_default_context())
fd, ruta_tmp = tempfile.mkstemp(); os.fchmod(fd, 0o600)
```

## 16. Tools and verification (shift-left)

Rules are verified automatically; always use the venv interpreter by path.

| Goal                         | Tool                              | Command                                              |
| ---------------------------- | --------------------------------- | ---------------------------------------------------- |
| SAST for insecure patterns   | Bandit                            | `.venv/bin/python -m bandit -r app -ll`              |
| SAST with OWASP rules        | Semgrep                           | `.venv/bin/python -m semgrep --config p/python app`  |
| Vulnerable dependencies      | pip-audit                         | `.venv/bin/python -m pip_audit -r requirements.txt`  |
| Secrets in the repository    | gitleaks / detect-secrets         | `gitleaks detect` (pre-commit and CI)                |
| Strict typing                | mypy                              | `.venv/bin/python -m mypy app`                       |
| Linter with security rules   | Ruff (`S` family, flake8-bandit)  | `.venv/bin/python -m ruff check --select S app`      |

```text
# WRONG: global interpreter, tools not scoped to the project
pip install bandit && bandit -r .

# CORRECT
.venv/bin/python -m pip install bandit
.venv/bin/python -m bandit -r app -ll
```

- MUST run SAST and dependency auditing in CI and block merges on high-severity findings.
- MUST add security tests (malicious inputs, limits, IDOR, authorization denied, path traversal).
- SHOULD perform a security review (STRIDE threat modeling) when adding new endpoints or flows.
- These tools are not part of `requirements.txt` until the spec requires them; if adopted, install them in `.venv` and add them in the same change.

```python
# CORRECT: security tests (pytest + TestClient)
def test_rechaza_campos_desconocidos(client):
    r = client.post("/empleados", json={"nombre": "Ana Lopez", "email": "ana@empresa.com", "cargo": "analista", "es_admin": True})
    assert r.status_code == 422

def test_inyeccion_sql_en_nombre_no_rompe(client):
    r = client.get("/empleados", params={"nombre": "' OR '1'='1"})
    assert r.status_code in (200, 422)
    assert r.json() == [] or isinstance(r.json(), list)

def test_limit_tiene_tope(client):
    assert client.get("/empleados", params={"limit": 10_000_000}).status_code == 422
```

## 17. Quick review checklist

- [ ] All external input validated with Pydantic (types, ranges, lengths, `extra="forbid"`).
- [ ] No `eval`/`exec`/`pickle`/`yaml.load`/`shell=True`/`verify=False`.
- [ ] SQL parameterized; no string concatenation.
- [ ] Secrets kept out of code and logs; environment files ignored by git.
- [ ] Passwords hashed with Argon2/bcrypt; randomness from `secrets`.
- [ ] Per-resource authorization on every endpoint; deny by default.
- [ ] Generic errors to the client, detail only in logs; no `except: pass`.
- [ ] Timeouts on every network call; SSRF and path traversal protection.
- [ ] `response_model` to avoid leaking fields; pagination with a cap.
- [ ] Restrictive CORS, security headers, rate limiting.
- [ ] Dependencies audited, pinned and inside `.venv`.
- [ ] Bandit / Semgrep / pip-audit with no high findings.
