#!/usr/bin/env python3
"""Sitedeki dış linkleri kontrol eder (Merter rehberi ve Telegram eşleşmeleri). Sonuç şifreli data/link_rapor.bin;
herkese açık iş kayıtlarına sadece sayılar yazılır."""
import concurrent.futures as cf, os, re, sys, urllib.request, urllib.error, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tg_eslestir as tg

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'


def topla(o):
    L = {}
    m = tg.coz(os.path.join(tg.DATA, 'merter.bin'), o)
    for t in m['toptanci']:
        for y in t.get('satan', []):
            L.setdefault(y['u'], 'merter:' + t['ad'])
        for x in t.get('ornek', []):
            L.setdefault(x['l'], 'merter-kanit:' + t['ad'])
        if t.get('site'):
            L.setdefault(t['site'], 'merter-site:' + t['ad'])
        if t.get('ig'):
            L.setdefault('https://www.instagram.com/' + t['ig'] + '/', 'merter-ig:' + t['ad'])
        if t.get('tg'):
            L.setdefault('https://t.me/' + t['tg'], 'merter-tg:' + t['ad'])
    for r in tg.coz(os.path.join(tg.DATA, 'tg_liste.bin'), o):
        for x in (r.get('ayni') or []) + (r.get('benzer') or [])[:4]:
            if isinstance(x, dict) and x.get('link'):
                L.setdefault(x['link'], 'kar:' + r['id'])
    # her rakip kataloğundan rastgele 8 ürün (sitenin geri kalanındaki ürün linkleri bunlardan gelir)
    import glob, random
    random.seed(7)
    for f in glob.glob(os.path.join(tg.DATA, 'katalog', '*.bin')):
        try:
            rows = [r for r in tg.coz(f, o) if r.get('l')]
        except Exception:
            continue
        for r in random.sample(rows, min(8, len(rows))):
            L.setdefault(r['l'], 'katalog:' + os.path.basename(f)[:-4])
    return L


def kontrol(u):
    try:
        req = urllib.request.Request(u, headers={'User-Agent': UA, 'Accept': 'text/html,*/*', 'Accept-Language': 'tr-TR,tr;q=0.9'})
        with urllib.request.urlopen(req, timeout=25) as r:
            h = r.read(400000).decode('utf-8', 'ignore')
            son = r.geturl()
            yok = bool(re.search(r'(?i)ürün bulunamadı|sayfa bulunamadı|page not found|404 not found|aradığınız sayfa|ürün satışta değil|stokta yok|tükendi', h[:200000]))
            return {'s': r.status, 'son': son, 'yok': yok}
    except urllib.error.HTTPError as e:
        return {'s': e.code}
    except Exception as e:
        return {'s': 0, 'h': type(e).__name__}


def main():
    o = tg.ozel_anahtar()
    L = topla(o)
    with cf.ThreadPoolExecutor(16) as ex:
        sonuc = dict(zip(L, ex.map(kontrol, L)))
    rapor = {u: dict(v, kaynak=L[u]) for u, v in sonuc.items()}
    open(os.path.join(tg.DATA, 'link_rapor.bin'), 'wb').write(tg.sifrele(rapor, o))
    from collections import Counter
    print('link:', len(rapor), 'durum:', dict(Counter(v['s'] for v in rapor.values())), 'sayfada "yok" yazısı:', sum(1 for v in rapor.values() if v.get('yok')))


if __name__ == '__main__':
    main()
