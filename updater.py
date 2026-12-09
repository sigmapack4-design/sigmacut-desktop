#!/usr/bin/env python3
"""Auto-update for SIGMA CUT desktop (Windows / Linux / macOS).

On EVERY launch a background thread checks the latest GitHub Release of
the public repo sigmapack4-design/sigmacut-desktop (anonymous API call —
no token needed on user machines). The result is cached in memory only
for the lifetime of that single run (to avoid hammering the API while
the UI polls); the cache is never persisted, and startup explicitly
resets it, so an old copy sitting in a folder for months still checks
fresh the moment it is run and prompts its user to update. The UI polls
/api/update/check and shows a prominent update modal when a newer
version exists.

Each platform updates from its own release asset:

    Windows -> SigmaCut.exe      (single-file exe)
    Linux   -> SigmaCut-Linux    (single-file binary)
    macOS   -> SigmaCut-macOS.zip (zipped SigmaCut.app bundle)

Applying an update only works in a frozen (PyInstaller) build: the new
asset is downloaded to a temp folder and its size is verified against
the release asset metadata; only then is a small helper script written
that waits for this process to exit, swaps the app in, relaunches it
and cleans up. The running app is never touched before the download is
complete and verified, so a failed update can never break the
installed app.
"""
import os
import re
import subprocess
import sys
import tempfile
import threading
import time

import requests

from version import VERSION

REPO = 'sigmapack4-design/sigmacut-desktop'
LATEST_URL = f'https://api.github.com/repos/{REPO}/releases/latest'
CHECK_TIMEOUT = 10
CACHE_TTL = 3600  # seconds

ASSET_NAMES = {
    'windows': 'SigmaCut.exe',
    'linux': 'SigmaCut-Linux',
    'macos': 'SigmaCut-macOS.zip',
}

_cache = {'checked_at': 0.0, 'result': None}
_cache_lock = threading.Lock()


def current_platform():
    """'windows' | 'linux' | 'macos' for the OS we are running on."""
    if sys.platform.startswith('win'):
        return 'windows'
    if sys.platform == 'darwin':
        return 'macos'
    return 'linux'


def asset_name():
    """The release asset that updates this platform."""
    return ASSET_NAMES[current_platform()]


def reset_cache():
    """Drop any cached check result. Called once at startup so every
    launch performs a genuinely fresh update check — the cache below
    only deduplicates checks within a single run of the app."""
    with _cache_lock:
        _cache['result'] = None
        _cache['checked_at'] = 0.0


def parse_version(text):
    """'v1.2.0' / '1.2.0' -> (1, 2, 0); None when no version is found."""
    if not text:
        return None
    m = re.search(r'(\d+)\.(\d+)\.(\d+)', str(text))
    if not m:
        return None
    return tuple(int(x) for x in m.groups())


def is_newer(latest, current):
    """True when `latest` is a strictly higher version than `current`."""
    lv, cv = parse_version(latest), parse_version(current)
    if lv is None or cv is None:
        return False
    return lv > cv


def _fetch_latest():
    r = requests.get(LATEST_URL, timeout=CHECK_TIMEOUT,
                     headers={'Accept': 'application/vnd.github+json',
                              'User-Agent': 'SigmaCut-Updater'})
    r.raise_for_status()
    rel = r.json()
    tag = rel.get('tag_name') or ''
    wanted = asset_name()
    asset = None
    for a in rel.get('assets') or []:
        if a.get('name') == wanted:
            asset = {'name': a['name'], 'size': a.get('size'),
                     'url': a.get('browser_download_url')}
            break
    return {
        'current': VERSION,
        'latest': tag.lstrip('v') if tag else None,
        'tag': tag,
        'update_available': bool(asset) and is_newer(tag, VERSION),
        'release_notes': (rel.get('body') or '').strip(),
        'asset': asset,
    }


def check_for_update(force=False):
    """Cached update check. Never raises: on any failure (offline, GitHub
    down, no release yet) it returns update_available=False."""
    now = time.time()
    with _cache_lock:
        cached = _cache['result']
        if (not force and cached is not None
                and now - _cache['checked_at'] < CACHE_TTL):
            return cached
    try:
        result = _fetch_latest()
    except Exception as e:  # offline / API error — stay silent
        result = {'current': VERSION, 'latest': None, 'tag': None,
                  'update_available': False, 'release_notes': '',
                  'asset': None, 'error': str(e)}
    with _cache_lock:
        _cache['result'] = result
        _cache['checked_at'] = now
    return result


def start_background_check():
    """Kick off a check in a daemon thread; never blocks startup."""
    threading.Thread(target=check_for_update, kwargs={'force': True},
                     daemon=True).start()


def is_frozen():
    return bool(getattr(sys, 'frozen', False))


def _delayed_exit():
    time.sleep(1.0)
    os._exit(0)


# ---------------------------------------------------------------------------
# Windows: batch-script swap (unchanged, proven flow)
# ---------------------------------------------------------------------------

def _updater_bat(new_exe, target_exe, bat_path):
    lines = [
        '@echo off',
        'setlocal',
        'set "TRIES=0"',
        ':retry',
        'timeout /t 2 /nobreak >nul',
        f'move /y "{new_exe}" "{target_exe}" >nul 2>&1',
        'if not errorlevel 1 goto done',
        'set /a TRIES+=1',
        'if %TRIES% GEQ 45 goto fail',
        'goto retry',
        ':done',
        f'start "" "{target_exe}"',
        'goto cleanup',
        ':fail',
        f'del "{new_exe}" >nul 2>&1',
        ':cleanup',
        f'del "{bat_path}" >nul 2>&1',
        '',
    ]
    return '\r\n'.join(lines)


def _apply_windows(new_file):
    target_exe = os.path.abspath(sys.executable)
    bat_path = os.path.join(tempfile.gettempdir(), 'sigmacut-updater.bat')
    with open(bat_path, 'w') as f:
        f.write(_updater_bat(new_file, target_exe, bat_path))
    flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(['cmd', '/c', bat_path], creationflags=flags,
                     close_fds=True)
    threading.Thread(target=_delayed_exit, daemon=True).start()


# ---------------------------------------------------------------------------
# Linux / macOS: POSIX shell-script swap
# ---------------------------------------------------------------------------

_WAIT_LOOP = """\
TRIES=0
while kill -0 {pid} 2>/dev/null; do
  TRIES=$((TRIES+1))
  if [ $TRIES -ge 90 ]; then break; fi
  sleep 1
done
"""


def _spawn_sh(script_text, script_name):
    script_path = os.path.join(tempfile.gettempdir(), script_name)
    with open(script_path, 'w') as f:
        f.write(script_text)
    os.chmod(script_path, 0o755)
    devnull = open(os.devnull, 'wb')
    subprocess.Popen(['sh', script_path], start_new_session=True,
                     stdin=devnull, stdout=devnull, stderr=devnull,
                     close_fds=True)
    threading.Thread(target=_delayed_exit, daemon=True).start()
    return script_path


def _apply_linux(new_file):
    target = os.path.abspath(sys.executable)
    script = '#!/bin/sh\n' + _WAIT_LOOP.format(pid=os.getpid())
    script += f'mv -f "{new_file}" "{target}"\n'
    script += f'chmod +x "{target}"\n'
    script += f'"{target}" >/dev/null 2>&1 &\n'
    script += 'rm -f "$0"\n'
    _spawn_sh(script, 'sigmacut-updater.sh')


def _macos_app_bundle():
    """Path of the .app bundle containing sys.executable, or None."""
    parts = os.path.abspath(sys.executable).split(os.sep)
    for i, part in enumerate(parts):
        if part.endswith('.app'):
            return os.sep.join(parts[:i + 1])
    return None


def _apply_macos(new_zip):
    app_path = _macos_app_bundle()
    if not app_path:
        return False, ('The update was downloaded, but the app bundle '
                       'could not be located, so nothing was changed. '
                       'Please download the new version manually.')
    work = os.path.join(tempfile.gettempdir(), 'sigmacut-update-extract')
    script = '#!/bin/sh\n' + _WAIT_LOOP.format(pid=os.getpid())
    script += f'rm -rf "{work}"\nmkdir -p "{work}"\n'
    script += f'/usr/bin/ditto -x -k "{new_zip}" "{work}"\n'
    script += 'NEWAPP=$(find "' + work + '" -maxdepth 2 -name "*.app" -type d | head -n 1)\n'
    script += 'if [ -n "$NEWAPP" ]; then\n'
    script += f'  rm -rf "{app_path}"\n'
    script += f'  mv "$NEWAPP" "{app_path}"\n'
    script += f'  /usr/bin/open "{app_path}"\n'
    script += 'fi\n'
    script += f'rm -rf "{work}" "{new_zip}"\n'
    script += 'rm -f "$0"\n'
    _spawn_sh(script, 'sigmacut-updater.sh')
    return True, None


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

_TEMP_NAMES = {
    'windows': 'SigmaCut-update.exe',
    'linux': 'SigmaCut-update-linux',
    'macos': 'SigmaCut-update-macos.zip',
}


def apply_update():
    """Download the latest release asset for this platform and swap it
    in on exit.

    Returns (ok, message). Only works when running as a frozen
    (PyInstaller) build; in dev mode it returns a clear explanation
    instead.
    """
    if not is_frozen():
        return False, ('Updates only work in the installed app. This is '
                       'the development version, so no update was applied.')
    info = check_for_update(force=True)
    asset = info.get('asset')
    if not info.get('update_available') or not asset or not asset.get('url'):
        return False, 'No update is available right now.'

    platform = current_platform()
    new_file = os.path.join(tempfile.gettempdir(), _TEMP_NAMES[platform])
    try:
        with requests.get(asset['url'], stream=True, timeout=180,
                          headers={'User-Agent': 'SigmaCut-Updater'}) as r:
            r.raise_for_status()
            with open(new_file, 'wb') as f:
                for chunk in r.iter_content(chunk_size=256 * 1024):
                    if chunk:
                        f.write(chunk)
    except Exception as e:
        return False, f'The update could not be downloaded ({e}). Please check your connection and try again.'

    # Verify the download is complete before touching the installed app.
    try:
        actual = os.path.getsize(new_file)
    except OSError:
        return False, 'The update could not be downloaded. Please try again.'
    if asset.get('size') is not None and actual != asset['size']:
        try:
            os.unlink(new_file)
        except OSError:
            pass
        return False, ('The downloaded update was incomplete, so nothing '
                       'was changed. Please try again.')

    try:
        if platform == 'windows':
            _apply_windows(new_file)
        elif platform == 'macos':
            ok, err = _apply_macos(new_file)
            if not ok:
                return False, err
        else:
            os.chmod(new_file, 0o755)
            _apply_linux(new_file)
    except Exception as e:
        return False, f'The update was downloaded but could not be started ({e}).'
    return True, ('Update downloaded. SIGMA CUT will now restart to finish '
                  'installing the new version.')
