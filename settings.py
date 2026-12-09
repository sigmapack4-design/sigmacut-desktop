#!/usr/bin/env python3
"""User settings for SIGMA CUT desktop: Groq API keys (unlimited), stored
locally in settings.json inside the app data dir. Keys never leave the
user's PC except in requests to api.groq.com.

The Settings UI shows saved keys masked (last 4 chars only). When the UI
saves, an untouched saved-key row is sent back as its masked placeholder
("...ab12"); resolve_keys() maps such placeholders back to the stored
full keys so users can add/remove individual keys without re-typing the
ones they keep.
"""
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


def _clean(keys):
    """Strip, drop empties, de-duplicate (order preserved). No count cap."""
    cleaned, seen = [], set()
    for k in keys or []:
        k = (k or '').strip()
        if k and k not in seen:
            seen.add(k)
            cleaned.append(k)
    return cleaned


def get_keys():
    """All saved Groq API keys, cleaned. There is no limit on how many."""
    return _clean(load().get('groq_keys') or [])


def set_keys(keys):
    cleaned = _clean(keys)
    data = load()
    data['groq_keys'] = cleaned
    save(data)
    return cleaned


def _mask(key):
    return ('...' + key[-4:]) if len(key) >= 4 else '...'


def masked_keys():
    """Keys safe to show in the UI: only the last 4 characters."""
    return [_mask(k) for k in get_keys()]


def _is_placeholder(entry):
    """A UI placeholder for an already-saved key looks like '...ab12'."""
    return entry.startswith('...') and len(entry) <= 8


def resolve_keys(entries):
    """Turn the Settings UI's submitted rows into the real key list.

    Each entry is either a full key typed by the user, or a masked
    placeholder ('...' + last 4) meaning "keep the saved key with this
    ending". Placeholders consume stored keys in order, so two saved keys
    that happen to share the same last 4 characters still resolve to two
    distinct keys. Unknown placeholders are ignored.
    """
    stored = get_keys()
    used = [False] * len(stored)
    resolved = []
    for entry in entries or []:
        entry = (entry or '').strip()
        if not entry:
            continue
        if _is_placeholder(entry):
            suffix = entry[3:]
            match = None
            for i, key in enumerate(stored):
                if not used[i] and _mask(key) == entry:
                    match = i
                    break
            if match is None and suffix:
                for i, key in enumerate(stored):
                    if not used[i] and key.endswith(suffix):
                        match = i
                        break
            if match is not None:
                used[match] = True
                resolved.append(stored[match])
            continue
        resolved.append(entry)
    return _clean(resolved)
