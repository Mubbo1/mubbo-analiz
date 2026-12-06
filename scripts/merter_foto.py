#!/usr/bin/env python3
"""Merter rehberi: "bu toptancının ürününü satan firmalar" satırlarına iki fotoğraf ekler ve aynılığı ölçer.

Her satırda toptancının fotoğrafı (Telegram paylaşımı ya da toptancı sitesi) ile satan firmanın ürün sayfasındaki
fotoğraf (Instagram gönderisi, site, Trendyol, Hepsiburada) karşılaştırılır. Görüntü benzerliği (sitedeki fotoğrafla
aramayla aynı model) data/merter_foto.bin içine yazılır; merter.py yalnız çok yüksek benzerlikteki satırları gösterir.

Kullanım: MUBBO_SIFRE=... python3 scripts/merter_foto.py   (GitHub Actions'ta çalışır; siteler oradan açılır)
"""
import concurrent.futures as cf, html, io, json, os, re, sys, glob, urllib.request
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tg_eslestir as tg
import gomme

DATA = tg.DATA
UA = gomme.UA


def getir(url, accept='text/html,*/*'):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': accept, 'Accept-Language': 'tr-TR,tr;q=0.9'})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()


FIYAT = {}   # link -> satış fiyatı (sayfada yazıyorsa)


def sayfa_fiyati(h):
    """Ürün sayfasındaki satış fiyatı: önce yapısal veri (JSON-LD / meta), yoksa boş."""
    for rx in (r'(?:product:price:amount|og:price:amount)"[^>]*content="([\d.,]+)"', r'content="([\d.,]+)"[^>]*(?:product:price:amount|og:price:amount)',
               r'"@type"\s*:\s*"Offer"[^}]*?"price"\s*:\s*"?([\d.,]+)', r'"price"\s*:\s*"?([\d.,]+)"?\s*,\s*"priceCurrency"\s*:\s*"TRY"',
               r'"priceCurrency"\s*:\s*"TRY"\s*,\s*"price"\s*:\s*"?([\d.,]+)', r'itemprop="price"[^>]*content="([\d.,]+)"',
               # yapısal veri yoksa: sayfa içi JSON ve fiyat alanları (rastgele "TL" yazıları alınmaz: kargo eşiği vb. karışmasın)
               r'"productPriceKDVIncluded"\s*:\s*(\d+(?:\.\d+)?)',   # Ticimax siteleri: KDV dahil satış fiyatı (indirimli)
               r'"(?:discountedPrice|salePrice|sellingPrice|price)"\s*:\s*"?(\d[\d.,]*)"?', r'data-(?:price|fiyat)="(\d[\d.,]*)"',
               r'(?:indirimliFiyat|discount-price|product-price|urunFiyat|sale-price)[^>]*>\s*(?:<[^>]+>\s*)*(\d{1,3}(?:\.\d{3})*,\d{2})'):
        m = re.search(rx, h)
        if m:
            v = m.group(1)
            if ',' in v and '.' in v:
                v = v.replace('.', '').replace(',', '.') if v.rfind(',') > v.rfind('.') else v.replace(',', '')
            elif ',' in v:
                v = v.replace(',', '.') if len(v.split(',')[1]) == 2 else v.replace(',', '')
            try:
                f = float(v)
                if 50 <= f <= 50000:
                    return round(f, 2)
            except ValueError:
                pass
    return None


def satici_gorselleri(u):
    """Satan firmanın ürün sayfasından fotoğraf adresleri (fiyat da FIYAT'a yazılır)."""
    m = re.search(r'instagram\.com/(?:[^/]+/)?(p|reel)/([A-Za-z0-9_-]+)', u)
    try:
        if m:
            h = getir(f'https://www.instagram.com/{m.group(1)}/{m.group(2)}/embed/captioned/').decode('utf-8', 'ignore')
            l = re.findall(r'class="EmbeddedMediaImage"[^>]*src="([^"]+)"', h) + re.findall(r'"display_url"\s*:\s*"([^"]+)"', h)
            return [html.unescape(x).replace('\\/', '/').replace('\\u0026', '&') for x in l][:3]
        if 'instagram.com' in u:
            return []
        h = getir(u).decode('utf-8', 'ignore')
        FIYAT[u] = sayfa_fiyati(h)
        l = re.findall(r'<meta[^>]+(?:property|name)="(?:og:image|twitter:image)(?::secure_url)?"[^>]+content="([^"]+)"', h)
        l += re.findall(r'<meta[^>]+content="([^"]+)"[^>]+(?:property|name)="(?:og:image|twitter:image)"', h)
        l += re.findall(r'"image"\s*:\s*\[?\s*"(https?:[^"]+)"', h)
        out = []
        for x in l:
            x = html.unescape(x).replace('\\/', '/')
            if x.startswith('//'):
                x = 'https:' + x
            if x not in out and not x.endswith('.svg'):
                out.append(x)
        return out[:4]
    except Exception as e:
        print('  sayfa açılamadı', u[:70], type(e).__name__)
        return []


def resim(veri):
    try:
        return Image.open(io.BytesIO(veri)).convert('RGB')
    except Exception:
        return None


def resim_url(u):
    try:
        return resim(getir(u, 'image/*'))
    except Exception:
        return None


def main():
    o = tg.ozel_anahtar()
    d = json.load(open(os.path.join(DATA, 'merter_satici.json')))
    satirlar = [(t, x) for t, v in d.items() for x in v if x.get('k') == 'foto' and x.get('post')]
    # toptancı fotoğrafları
    lazim = {x['post'] for _, x in satirlar}
    # aynı ürünün 3 dakika içindeki tüm paylaşımları (diğer renkler dahil) toptancı fotoğrafı sayılır
    from datetime import datetime
    posts = []
    for f in glob.glob(os.path.join(DATA, 'tg', '*.bin')):
        posts += tg.coz(f, o)
    posts = sorted({(str(p['kanal']), str(p['id'])): p for p in posts}.values(), key=lambda p: (str(p['kanal']), int(p['id'])))
    zt = lambda p: datetime.fromisoformat(p['tarih']).timestamp() if p.get('tarih') else 0
    gr = []
    for p in posts:
        if gr and gr[-1][-1]['kanal'] == p['kanal'] and abs(zt(p) - zt(gr[-1][-1])) <= 180:
            gr[-1].append(p)
        else:
            gr.append([p])
    topt = {}
    for g in gr:
        ks = [f"{p['kanal']}/{p['id']}" for p in g]
        if any(k in lazim for k in ks):
            for p in g:
                k = f"{p['kanal']}/{p['id']}"
                if k in lazim:   # önce gönderinin kendi fotoğrafları, sonra aynı ürünün diğer renkleri
                    sira = [p] + [q for q in g if q is not p]
                    topt[k] = [tg.img(b) for q in sira for b in q.get('fotolar', [])][:16]
    for _, x in satirlar:
        if x.get('tu') and x['post'] not in topt:
            im = resim_url(x['tu'])
            topt[x['post']] = [im] if im else []
    print('toptancı fotoğrafı bulunan gönderi:', sum(1 for k in lazim if topt.get(k)), '/', len(lazim))
    m = gomme.Model()

    def vek(ims):
        return m([gomme.on_isle(_jpeg(i)) for i in ims]).astype(np.float32) / 127.0

    tvek = {k: vek(v) for k, v in topt.items() if v}

    # Google Lens "tam eşleşmeler" sayfasındaki küçük resimler (Instagram/Trendyol gibi doğrudan açılamayan sayfalar için)
    lp = os.path.join(DATA, 'merter_lens.bin')
    lens = tg.coz(lp, o) if os.path.exists(lp) else {}

    def lens_resmi(x):
        for k, v in lens.get(x['post'], {}).items():
            if k in x['u']:
                if v.startswith('u:'):
                    return resim_url(v[2:])
                return tg.img(v)
        return None

    # Trendyol / Hepsiburada / Instagram sayfaları buradan açılamadığı için tarayıcıda okunan ürün fotoğrafları
    sp = os.path.join(DATA, 'merter_sayfa.bin')
    sayfa = tg.coz(sp, o) if os.path.exists(sp) else {}

    def is_(tx):
        t, x = tx
        if x['u'] in sayfa:
            urls = sayfa[x['u']].get('img', [])
        else:
            urls = satici_gorselleri(x['u'])
        ims = [i for i in (resim_url(u) for u in urls) if i is not None]
        li = lens_resmi(x)
        if not ims and 'instagram.com' in x['u'] and li is not None and not sayfa.get(x['u'], {}).get('yok'):
            ims = [li]                    # Instagram gönderisinin kendi küçük resmi (Lens o gönderiden aldı)
            li = None
        nsayfa = len(ims)                 # ilk nsayfa resim linkin açtığı sayfadan, sonuncusu Google Lens küçük resmi
        if li is not None:
            ims.append(li)
        return t, x, ims, nsayfa

    sonuc = {}
    with cf.ThreadPoolExecutor(12) as ex:
        for t, x, ims, nsayfa in ex.map(is_, satirlar):
            anahtar = t + '|' + x['u']
            tv = tvek.get(x['post'])
            if not ims or tv is None:
                sonuc[anahtar] = {'b': None}
                print(f'{t:16} {x["s"][:28]:28} foto yok')
                continue
            sv = vek(ims)
            s = sv @ tv.T
            i, j = np.unravel_index(np.argmax(s), s.shape)
            b = float(s[i, j])
            bs = float(s[:nsayfa].max()) if nsayfa else None   # linkin açtığı sayfadaki fotoğrafın benzerliği
            if nsayfa:   # sayfa açılabildiyse gösterilen fotoğraf da sayfadan olsun (link neyi açıyorsa o)
                i, j = np.unravel_index(np.argmax(s[:nsayfa]), s[:nsayfa].shape)
            fy = sayfa.get(x['u'], {}).get('fiyat') or FIYAT.get(x['u'])
            sonuc[anahtar] = {'b': round(b, 3), 'bs': round(bs, 3) if bs is not None else None, 'fy': fy,
                              'sf': tg.thumb_b64(ims[i], 240, 68), 'tf': tg.thumb_b64(topt[x['post']][j], 240, 68)}
            print(f'{t:16} {x["s"][:28]:28} {b:.3f}')
    open(os.path.join(DATA, 'merter_foto.bin'), 'wb').write(tg.sifrele(sonuc, o))
    bs = sorted(v['b'] for v in sonuc.values() if v['b'] is not None)
    print('fotoğrafı alınan:', len(bs), '/', len(sonuc), ' benzerlik dağılımı:', [round(bs[int(q * (len(bs) - 1))], 3) for q in (0, .25, .5, .75, 1)] if bs else '-')


def _jpeg(im):
    b = io.BytesIO(); im.save(b, 'JPEG', quality=90); return b.getvalue()


if __name__ == '__main__':
    main()
