#!/usr/bin/env python3
"""User settings for SIGMA CUT desktop: Groq API keys (1-3), stored locally
in settings.json inside the app data dir. Keys never leave the user's PC
except in requests to api.groq.com."""
import json
import os
import threading

from paths import data_dir

_lock = threading.Lock()


def settings_path():
    return os.path.join(data_dir(), 'settings.json')


def load():
    try:
        with open(settings_path()) as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def save(data):
    p = settings_path()
    tmp = p + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, p)


def get_keys():
    """Saved Groq API keys, cleaned: stripped, non-empty, de-duplicated."""
    raw = load().get('groq_keys') or []
    keys, seen = [], set()
    for k in raw:
        k = (k or '').strip()
        if k and k not in seen:
            seen.add(k)
            keys.append(k)
    return keys[:3]


def set_keys(keys):
    cleaned, seen = [], set()
    for k in keys or []:
        k = (k or '').strip()
        if k and k not in seen:
            seen.add(k)
            cleaned.append(k)
    data = load()
    data['groq_keys'] = cleaned[:3]
    save(data)
    return cleaned[:3]


def masked_keys():
    """Keys safe to show in the UI: only the last 4 characters."""
    return [('...' + k[-4:]) if len(k) >= 4 else '...' for k in get_keys()]
