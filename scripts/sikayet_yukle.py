#!/usr/bin/env python3
"""Tarayıcıdan gelen Şikayetvar verisini (data/sv_tmp.bin, scripts/sikayet_tarayici.js üretir) şifresini çözüp
data/sikayet_durum.bin'e işler ve geçici dosyayı siler.
Kullanım: MUBBO_SIFRE=... python3 scripts/sikayet_yukle.py <anahtar-hex>"""
import gzip, json, os, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sikayet as sk

yol = os.path.join(sk.DATA, 'sv_tmp.bin')
b = open(yol, 'rb').read()
d = json.loads(gzip.decompress(AESGCM(bytes.fromhex(sys.argv[1])).decrypt(b[:12], b[12:], None)))
sp = json.load(open(sk.SAYFA)); ters = {v: k for k, v in sp.items() if v}


def oku(y, bugun):
    x = d.get(ters[y]) or {}
    if x.get('e'):
        raise RuntimeError(x['e'][:60])
    k = [{'b': a, 'l': sk.SV + l, 't': sk.tarih(t, bugun) if t else None} for a, l, t in x.get('k', []) if l != '/hakkimizda']
    return {'puan': x.get('p'), 'degerlendirme': x.get('d', 0), 'sikayet': x['s'] if x.get('s') is not None else len(k), 'son': k[:10]}


sk.oku = oku; sk.bul = lambda m, a: None
sk.main()
os.remove(yol)
