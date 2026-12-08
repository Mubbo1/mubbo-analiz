"""Instagram DM'den gelen fiyatları toptancı karşılaştırmasına ekler ve ortalamaları yeniden hesaplar.
Kullanım: MUBBO_SIFRE=... python3 scripts/dm_guncelle.py fiyatlar.json
fiyatlar.json: {"kullaniciadi": 1500, "DIa6vwltXRj": 849, ...}  (anahtar: Instagram kullanıcı adı (@'siz) ya da gönderi kodu)
Kullanıcı adı verilirse o satıcının fiyatsız tüm gönderilerine yazılır.
Ayrıca --liste ile fiyat bekleyen Instagram satıcılarını yazdırır."""
import sys, json, statistics as st
sys.path.insert(0, 'scripts'); import tg_eslestir as tg

def hesapla(u):
    tk = u['tk']
    for x in u['ayni']:
        x['h'] = 1 if (x['f'] and x.get('stok', 1)) else 0
        x.pop('neden', None)
        if x['h'] and tk and x['f'] < tk * 1.15:
            x['h'] = 0; x['neden'] = 'toptan fiyatına çok yakın/altında, aynı kalite olmayabilir'
        if x['h'] and not tk and x['f'] < 400: x['h'] = 0
    u['ayni'].sort(key=lambda z: (z['f'] is None, -(z['f'] or 0)))
    u['a_n'] = len(u['ayni'])
    sat = {}
    for x in u['ayni']:
        if x['h']: sat.setdefault(x['k'].lower(), []).append(x['f'])
    fy = sorted(st.median(v) for v in sat.values())
    for k in ('a_min', 'a_max', 'a_orta', 'a_ort', 'a_ust'): u.pop(k, None)
    u['a_fn'] = len(fy)
    if fy:
        u['a_min'], u['a_max'], u['a_orta'], u['a_ort'] = fy[0], fy[-1], round(st.median(fy)), round(st.mean(fy))
        u['a_ust'] = round(st.quantiles(fy, n=4, method='inclusive')[2]) if len(fy) >= 3 else round(fy[-1])

o = tg.ozel_anahtar(); d = tg.coz('data/toptan_kars.bin', o)
if sys.argv[1] == '--liste':
    s = {}
    for u in d['urunler']:
        for x in u['ayni']:
            if 'instagram.com' in x['u'] and x['k'].startswith('@'):
                s.setdefault(x['k'][1:], []).append((x['u'].rstrip('/').split('/')[-1], u['id'], u['ad'], x['f']))
    print(json.dumps(s, ensure_ascii=False, indent=0)); sys.exit()
F = json.load(open(sys.argv[1])); n = 0
for u in d['urunler']:
    for x in u['ayni']:
        if 'instagram.com' not in x['u']: continue
        kod = x['u'].rstrip('/').split('/')[-1]; us = x['k'][1:] if x['k'].startswith('@') else None
        if kod in F: x['f'] = F[kod]; x['dm'] = 1; n += 1
        elif us in F and (not x['f'] or x.get('dm')): x['f'] = F[us]; x['dm'] = 1; n += 1
    hesapla(u)
open('data/toptan_kars.bin', 'wb').write(tg.sifrele(d, o))
print(n, 'ilana fiyat yazıldı')
