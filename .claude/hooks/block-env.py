import json
import re
import sys

data = json.load(sys.stdin)
texto = json.dumps(data.get("tool_input", {}))
patron = re.compile(r"(?<![\w-])\.env(?!\.example|\.sample|\.template)(?![\w-])|\.env\.(?!example|sample|template)\w+")

if patron.search(texto):
    print("Bloqueado: acceso a ficheros .env no permitido.", file=sys.stderr)
    sys.exit(2)
