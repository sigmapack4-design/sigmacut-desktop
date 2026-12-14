#!/usr/bin/env python3
"""Offline Pro license keys (Ed25519, pure Python verify).

Key = SIGMA-<base32(payload_json + 64-byte signature)>. Payload carries
plan, buyer name/email and expiry (1 year from issue). The app embeds only
the public key; the private seed stays with the seller (admin generator).
No server, no activation phone-home: verification is fully offline.
"""
import base64, hashlib, json, os, time
import settings as settings_mod

PUBLIC_KEY_HEX = "6349f1ee3628b875fcd0601da1702638e66b76a71ea40fc57faa6129429963a6"
PRICE_USD_YEAR = 29

# --- Ed25519 (RFC 8032) ---
_b, _q, _l = 256, 2**255 - 19, 2**252 + 27742317777372353535851937790883648493
_d = -121665 * pow(121666, _q - 2, _q) % _q
_I = pow(2, (_q - 1) // 4, _q)
def _H(m): return hashlib.sha512(m).digest()
def _expmod(b, e, m):
    return pow(b, e, m)
def _inv(x): return pow(x, _q - 2, _q)
_By = 4 * _inv(5) % _q
_Bx = pow((_By*_By - 1) * _inv(_d*_By*_By + 1), (_q + 3) // 8, _q)
if (_Bx*_Bx - (_By*_By - 1) * _inv(_d*_By*_By + 1)) % _q != 0:
    _Bx = _Bx * _I % _q
if _Bx % 2 != 0:
    _Bx = _q - _Bx
_B = (_Bx, _By)
def _edwards(P, Q):
    x1, y1 = P; x2, y2 = Q
    t = _d * x1 * x2 * y1 * y2 % _q
    return ((x1*y2 + x2*y1) * _inv(1 + t) % _q,
            (y1*y2 + x1*x2) * _inv(1 - t) % _q)
def _scalarmult(P, e):
    if e == 0: return (0, 1)
    Q = _scalarmult(P, e // 2); Q = _edwards(Q, Q)
    return _edwards(Q, P) if e & 1 else Q
def _encodeint(y):
    return y.to_bytes(32, 'little')
def _encodepoint(P):
    x, y = P
    bits = [(y >> i) & 1 for i in range(255)] + [x & 1]
    return bytes(sum(bits[i*8+j] << j for j in range(8)) for i in range(32))
def _decodeint(s): return int.from_bytes(s, 'little')
def _decodepoint(s):
    y = int.from_bytes(s, 'little') & (2**255 - 1)
    sign = (s[31] >> 7) & 1
    x = pow((y*y - 1) * _inv(_d*y*y + 1), (_q + 3) // 8, _q)
    if (x*x - (y*y - 1) * _inv(_d*y*y + 1)) % _q != 0:
        x = x * _I % _q
    if x % 2 != sign:
        x = _q - x
    return (x, y)
def _Hint(m): return int.from_bytes(_H(m), 'little')
def public_key(seed32):
    h = _H(seed32); a = 2**254 + sum(2**i * ((h[i//8] >> (i % 8)) & 1) for i in range(3, 254))
    return _encodepoint(_scalarmult(_B, a))
def sign(seed32, msg):
    h = _H(seed32); a = 2**254 + sum(2**i * ((h[i//8] >> (i % 8)) & 1) for i in range(3, 254))
    pk = _encodepoint(_scalarmult(_B, a))
    r = _Hint(h[32:64] + msg) % _l
    R = _encodepoint(_scalarmult(_B, r))
    S = (r + _Hint(R + pk + msg) * a) % _l
    return R + _encodeint(S)
def verify(pk, msg, sig):
    if len(sig) != 64: return False
    R = _decodepoint(sig[:32]); A = _decodepoint(pk); S = _decodeint(sig[32:])
    if S >= _l: return False
    h = _Hint(sig[:32] + pk + msg) % _l
    return _scalarmult(_B, S) == _edwards(R, _scalarmult(A, h))

# --- license keys ---
def make_key(seed32, name, email, days=365):
    now = int(time.time())
    payload = {'plan': 'pro', 'name': name, 'email': email,
               'iat': now, 'exp': now + days * 86400}
    raw = json.dumps(payload, separators=(',', ':')).encode()
    blob = raw + b'.' + sign(seed32, raw)
    b32 = base64.b32encode(blob).decode().rstrip('=')
    return 'SIGMA-' + '-'.join(b32[i:i+8] for i in range(0, len(b32), 8)), payload

def parse_key(key):
    try:
        b32 = ''.join((key or '').strip().upper().replace('SIGMA-', '').split('-'))
        blob = base64.b32decode(b32 + '=' * (-len(b32) % 8))
        raw, sig = blob.rsplit(b'.', 1)
        payload = json.loads(raw)
        if not verify(bytes.fromhex(PUBLIC_KEY_HEX), raw, sig):
            return None, 'Invalid license key.'
        if payload.get('plan') != 'pro':
            return None, 'Invalid license plan.'
        if payload.get('exp', 0) < time.time():
            return payload, 'License expired. Renew Pro ($29/year) to keep Pro features.'
        return payload, None
    except Exception:
        return None, 'Invalid license key.'

def status():
    key = (settings_mod.load() or {}).get('pro_license', '')
    if not key:
        return {'pro': False, 'plan': 'free', 'price_usd_year': PRICE_USD_YEAR}
    payload, err = parse_key(key)
    if err or not payload:
        return {'pro': False, 'plan': 'free', 'error': err, 'price_usd_year': PRICE_USD_YEAR}
    return {'pro': True, 'plan': 'pro', 'name': payload.get('name'),
            'email': payload.get('email'), 'expires': payload.get('exp'),
            'days_left': max(0, int((payload['exp'] - time.time()) // 86400)),
            'price_usd_year': PRICE_USD_YEAR}

def activate(key):
    payload, err = parse_key(key)
    if err:
        return None, err
    data = settings_mod.load(); data['pro_license'] = key.strip(); settings_mod.save(data)
    return status(), None

def deactivate():
    data = settings_mod.load(); data.pop('pro_license', None); settings_mod.save(data)
    return status()
