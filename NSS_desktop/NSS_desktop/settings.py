"""Small user settings (language, theme, auto-lock) saved next to the vault, never inside it."""
import json

import vault as vt


def _path():
    return vt.vault_path().with_name("settings.json")


def load():
    try:
        data = json.loads(_path().read_text("utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def get(key, default=None):
    return load().get(key, default)


def save(**changes):
    """Merges the given values into settings.json. Failing to save is not an error."""
    data = load()
    data.update(changes)
    try:
        path = _path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), "utf-8")
    except OSError:
        pass
