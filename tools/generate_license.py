#!/usr/bin/env python3
"""Seller-only: generate a SIGMA CUT Pro license key ($29 / 1 year).
Usage: SIGMACUT_LICENSE_SEED=/path/license_seed.hex python3 tools/generate_license.py "Buyer Name" buyer@email.com
The seed file must NEVER be committed or shipped with the app."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import license as lic
seed_path = os.environ.get('SIGMACUT_LICENSE_SEED', '')
if not seed_path or not os.path.exists(seed_path):
    sys.exit('Set SIGMACUT_LICENSE_SEED to your private seed file path.')
if len(sys.argv) < 3:
    sys.exit(__doc__)
seed = bytes.fromhex(open(seed_path).read().strip())
key, payload = lic.make_key(seed, sys.argv[1], sys.argv[2], days=365)
print(key)
print('Expires:', payload['exp'])
