#!/usr/bin/env python3
"""Chiffre un fichier (AES-256-GCM, clé dérivée du mot de passe par PBKDF2-SHA256).
Usage: REPORT_PASSWORD=... python3 encrypt.py data/rapport.json data/rapport.enc.json"""
import base64, json, os, sys
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ITER = 200_000
src, dst = sys.argv[1], sys.argv[2]
pwd = os.environ.get('REPORT_PASSWORD')
if not pwd or len(pwd) < 12: sys.exit('REPORT_PASSWORD manquant ou trop court (12 caractères minimum).')
salt, iv = os.urandom(16), os.urandom(12)
key = PBKDF2HMAC(hashes.SHA256(), 32, salt, ITER).derive(pwd.encode())
ct = AESGCM(key).encrypt(iv, open(src, 'rb').read(), None)
b = lambda x: base64.b64encode(x).decode()
json.dump(dict(v=1, iter=ITER, salt=b(salt), iv=b(iv), ct=b(ct)), open(dst, 'w'))
