#!/usr/bin/env python3
"""SIGMA CUT desktop launcher.

Starts the local web server on 127.0.0.1 (port 8900, or the next free port)
and opens the UI in the user's default browser. This is the PyInstaller
entry point for SigmaCut.exe.
"""
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

import uvicorn

import app as app_module


def find_free_port(start=8900, tries=50):
    for port in range(start, start + tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(('127.0.0.1', port))
                return port
            except OSError:
                continue
    return start


def _open_browser(port):
    url = f'http://127.0.0.1:{port}/'
    for _ in range(80):
        try:
            with urllib.request.urlopen(url, timeout=1):
                break
        except Exception:
            time.sleep(0.25)
    webbrowser.open(url)


def main():
    # In a windowed (--noconsole) frozen build, stdout/stderr are None and
    # any library that tries to log/print would crash. Point them at devnull.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, 'w')
    if sys.stderr is None:
        sys.stderr = open(os.devnull, 'w')
    port = find_free_port()
    threading.Thread(target=_open_browser, args=(port,), daemon=True).start()
    # log_config=None: uvicorn's default logging config writes to sys.stderr,
    # which does not exist in a windowed exe.
    config = uvicorn.Config(app_module.app, host='127.0.0.1', port=port,
                            log_config=None, access_log=False)
    uvicorn.Server(config).run()


if __name__ == '__main__':
    main()
