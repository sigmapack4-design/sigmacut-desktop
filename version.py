#!/usr/bin/env python3
"""SIGMA CUT version — the single source of truth.

The backend reports this in /api/update/check, the UI shows it in the
footer, and the auto-updater compares it against the latest GitHub
Release tag of sigmapack4-design/sigmacut-desktop.

Release process: bump VERSION here, commit, push, then push a matching
git tag (e.g. v1.1.0) — GitHub Actions builds SigmaCut.exe and publishes
the Release automatically.
"""

VERSION = "1.2.0"
