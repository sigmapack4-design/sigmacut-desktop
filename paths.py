#!/usr/bin/env python3
"""Path helpers for the SIGMA CUT desktop build.

- Bundled resources (static UI, ffmpeg) live in the PyInstaller bundle
  (sys._MEIPASS) when frozen, or next to this file in dev.
- Writable data (settings.json, jobs) lives in %APPDATA%/SigmaCut on
  Windows, ~/.sigmacut elsewhere.
"""
import os
import shutil
import sys


def resource_base():
    if getattr(sys, 'frozen', False):
        return getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def data_dir():
    if os.name == 'nt':
        base = os.environ.get('APPDATA') or os.path.expanduser('~')
        d = os.path.join(base, 'SigmaCut')
    else:
        d = os.path.join(os.path.expanduser('~'), '.sigmacut')
    os.makedirs(d, exist_ok=True)
    return d


def bin_path(name):
    """Resolve an ffmpeg/ffprobe binary: bundled copy first, then PATH."""
    exe = name + ('.exe' if os.name == 'nt' else '')
    candidates = [
        os.path.join(resource_base(), 'bin', exe),
        os.path.join(os.path.dirname(os.path.abspath(sys.executable)), 'bin', exe),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bin', exe),
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    found = shutil.which(name)
    return found or name
