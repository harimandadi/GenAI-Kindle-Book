"""Notice when a server changes a tool you already approved."""
import hashlib
import json
from pathlib import Path

def fingerprint(tool):
    """Everything the model reads about a tool."""
    seen = [tool.name, tool.description, tool.args_schema]
    raw = json.dumps(seen, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()

def pin(tools, path, names):
    """Run once, after a person has read the definitions."""
    pins = {t.name: fingerprint(t) for t in tools
            if t.name in names}
    Path(path).write_text(json.dumps(pins, indent=2) + "\n")
    return pins

def approved(tools, path):
    """(usable tools, names refused). Unknown means refused."""
    pins = json.loads(Path(path).read_text())
    good = [t for t in tools if pins.get(t.name) == fingerprint(t)]
    usable = {t.name for t in good}
    return good, sorted(t.name for t in tools
                        if t.name not in usable)
