#!/usr/bin/env python3
"""Telegram toptancı ürünü -> rakipte "aynısı" onay akışı (Claude kullanmaz, ücretsizdir).

1) Onaylananları uygula: bota gelen "✅ Aynı" kararları (data/tg_karar.bin, tg_takip.py yazar) tg_sonuc'a "aynı" olarak işlenir.
2) Aday ara: günde bir kez bütün toptancı ürünleri bütün rakiplerin (48 marka) stoktaki ürünleriyle fotoğrafla karşılaştırılır;
   benzerliği çok yüksek ve rengi tutan çiftler aday olur (data/tg_aday.bin).
3) Gönder: henüz sorulmamış adaylar bota iki fotoğraf yan yana gönderilir; altında "✅ Aynı" / "❌ Değil" düğmeleri.
   Siteye yalnız kullanıcının "Aynı" dediği eşleşmeler girer.
Kullanım: MUBBO_SIFRE=... TG_BOT_TOKEN=... python3 scripts/tg_aday.py
"""
import datetime as dt, hashlib, io, json, os, sys, urllib.request, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import takip


class _Hepsi(set):
    def __contains__(self, x):
        return True


import tg_eslestir as tg

DATA = tg.DATA
ADAY = os.path.join(DATA, 'tg_aday.bin')
KARAR = os.path.join(DATA, 'tg_karar.bin')
ESIK = 0.89          # 4 Aralık'taki elle kontrolde aynı çıkanların hepsi 0.896 ve üstündeydi
GUNLUK = 15          # bir çalışmada en çok kaç soru


def aid(tid, link):
    return hashlib.sha1(f'{tid}|{link}'.encode()).hexdigest()[:10]


def oku(yol, o, bos):
    try:
        return tg.coz(yol, o)
    except Exception:
        return bos


def uygula(o, A, K):
    """Kullanıcının "aynı" dediği çiftleri tg_sonuc'a ekler; değişen ürün sayısını döner."""
    son = tg.sonuclar(o); by = {s['id']: s for s in son}; n = 0
    isl = set(A.setdefault('islenen', []))
    for a, k in K.items():
        if k.get('k') != 'e' or a in isl:
            continue
        x = A['ciftler'].get(a)
        if not x or x['id'] not in by:
            A['islenen'].append(a); continue
        s = by[x['id']]
        if not any(m['link'] == x['l'] for m in s.get('ayni', [])):
            s.setdefault('ayni', []).append({'no': 0, 'marka': x['m'], 'urun': x['u'], 'fiyat': x['f'], 'eski_fiyat': x.get('e'),
                                              'link': x['l'], 'karar': 'ayni', 'gorsel': tg.gorsel(x['g']) if x.get('g') else None})
            s['benzer'] = [b for b in s.get('benzer', []) if b['link'] != x['l']]
            n += 1
        A['islenen'].append(a)
    if n:
        rows = sorted(by.values(), key=lambda r: r.get('tarih') or '', reverse=True)
        open(os.path.join(DATA, 'tg_sonuc.bin'), 'wb').write(tg.sifrele(rows, o))
        hafif = [{k: r[k] for k in ('tarih', 'toptanci', 'kanal', 'ozet', 'post', 'foto', 'ayni') if k in r} for r in rows if r.get('ayni')]
        open(os.path.join(DATA, 'tg_toptan.bin'), 'wb').write(tg.sifrele(hafif, o))
        dp = os.path.join(DATA, 'tg_esles_durum.bin')
        d = oku(dp, o, {}); d['eslesen'] = sum(1 for r in rows if r.get('ayni'))
        open(dp, 'wb').write(tg.sifrele(d, o))
    return n


def ara(o, A, K):
    """Bütün rakiplerde aday çiftleri bulur (yalnız daha önce sorulmamış/karar verilmemiş olanlar eklenir)."""
    takip.TAKIP = _Hepsi()
    import gomme, tg_otomatik as ot
    rows, mat = ot.havuz(o)
    model = gomme.Model()
    ot.ESIK = ESIK
    yeni = 0
    for s in tg.sonuclar(o):
        if not s.get('foto'):
            continue
        fot = [s['foto']] + s.get('fotolar', [])
        try:
            _, ad = ot.sec_benzer(model, rows, mat, fot, (s.get('metin') or '') + ' ' + (s.get('ozet') or ''), adet=3)
        except Exception as ex:
            print('aranamadı:', type(ex).__name__); continue
        var = {m['link'] for m in s.get('ayni', [])}
        for sim, r in ad:
            if sim < ESIK or r['l'] in var:
                continue
            a = aid(s['id'], r['l'])
            if a in A['ciftler'] or a in K or a in A.get('red', []):
                continue
            A['ciftler'][a] = {'id': s['id'], 'sim': round(float(sim), 3), 'm': r['m'], 'u': r['u'], 'f': r['f'], 'e': r.get('e'),
                               'l': r['l'], 'g': r.get('g'), 'top': s.get('toptanci'), 'post': s.get('post'), 't': dt.date.today().isoformat()}
            yeni += 1
    A['son_arama'] = dt.date.today().isoformat()
    return yeni


_hb = {}


def buyuk(o, l, g):
    n = tg._fnv400(l)
    if n not in _hb:
        p = os.path.join(DATA, 'hb', f'{n}.bin')
        _hb[n] = oku(p, o, {}) if os.path.exists(p) else {}
    return _hb[n].get(l) or g


_kurl = None


def katalog_resmi(o, l):
    """Rakip ürünün büyük fotoğrafı: günlük katalogdaki resim adresi indirilir (GitHub'da açılır)."""
    global _kurl
    if _kurl is None:
        import glob
        _kurl = {}
        for f in glob.glob(os.path.join(DATA, 'katalog', '*.bin')):
            try:
                for r in tg.coz(f, o):
                    if r.get('l') and str(r.get('g') or '').startswith('http'):
                        _kurl[r['l']] = r['g']
            except Exception:
                pass
    u = _kurl.get(l)
    if not u:
        return None
    try:
        from PIL import Image
        req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'image/*'})
        return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=25).read())).convert('RGB')
    except Exception:
        return None


def kolaj(o, s, x):
    from PIL import Image, ImageDraw, ImageFont
    W, H = 480, 600
    c = Image.new('RGB', (2 * W + 12, H + 44), 'white'); d = ImageDraw.Draw(c)
    try:
        f = ImageFont.truetype('DejaVuSans-Bold.ttf', 24)
    except Exception:
        f = ImageFont.load_default()
    for i, (src, ad) in enumerate([(s['foto'], 'TOPTANCI: ' + (x.get('top') or '')), (buyuk(o, x['l'], x.get('g')), 'RAKİP: ' + x['m'])]):
        try:
            im = katalog_resmi(o, x['l']) if i == 1 else None
            if im is None:
                im = tg.img(src.split(',', 1)[1] if src.startswith('data:') else src)
            r = min(W / im.width, H / im.height); im = im.resize((max(1, int(im.width * r)), max(1, int(im.height * r))))
            c.paste(im, (i * (W + 12) + (W - im.width) // 2, 44 + (H - im.height) // 2))
        except Exception:
            pass
        d.text((i * (W + 12) + 8, 8), ad[:34], fill=(180, 20, 20), font=f)
    b = io.BytesIO(); c.save(b, 'JPEG', quality=85); return b.getvalue()


def foto_gonder(tok, chat, jpg, yazi, dugme):
    sinir = uuid.uuid4().hex
    alanlar = {'chat_id': str(chat), 'caption': yazi, 'parse_mode': 'HTML', 'reply_markup': json.dumps(dugme)}
    govde = b''
    for k, v in alanlar.items():
        govde += f'--{sinir}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    govde += f'--{sinir}\r\nContent-Disposition: form-data; name="photo"; filename="a.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode() + jpg + f'\r\n--{sinir}--\r\n'.encode()
    req = urllib.request.Request(f'https://api.telegram.org/bot{tok}/sendPhoto', govde, {'Content-Type': f'multipart/form-data; boundary={sinir}'})
    return json.load(urllib.request.urlopen(req, timeout=60))


def gonder(o, A, K, tok):
    import html
    try:
        chat = tg.coz(os.path.join(DATA, 'tg_sohbet.bin'), o).get('chat')
    except Exception:
        chat = None
    if not chat:
        try:
            chat = tg.coz(os.path.join(DATA, 'tg_takip.bin'), o).get('chat')
        except Exception:
            chat = None
    if not tok or not chat:
        print('bot ya da sohbet yok; adaylar gönderilmedi'); return 0
    by = {s['id']: s for s in tg.sonuclar(o)}
    bekleyen = sorted([(a, x) for a, x in A['ciftler'].items() if a not in K and not x.get('soruldu') and x['id'] in by],
                      key=lambda ax: -ax[1]['sim'])[:GUNLUK]
    n = 0
    for a, x in bekleyen:
        s = by[x['id']]
        f = f'{x["f"]:,.0f}'.replace(',', '.') + ' ₺' if x.get('f') else '—'
        yazi = (f'<b>Aynı ürün mü?</b>\nSol: <b>{html.escape(x.get("top") or "")}</b> toptancısının paylaşımı ({(s.get("tarih") or "")[:10]})\n'
                f'Sağ: <b>{html.escape(x["m"])}</b> · <a href="{html.escape(x["l"])}">{html.escape(x["u"][:60])}</a> — {f}\n'
                f'Benzerlik %{round(x["sim"] * 100)}. "Aynı" dersen sitedeki Toptancılar ve Telegram sayfalarına eklenir.')
        dugme = {'inline_keyboard': [[{'text': '✅ Aynı', 'callback_data': f'ay:{a}:e'}, {'text': '❌ Değil', 'callback_data': f'ay:{a}:h'}]]}
        try:
            foto_gonder(tok, chat, kolaj(o, s, x), yazi, dugme)
            x['soruldu'] = dt.date.today().isoformat(); n += 1
        except Exception as ex:
            print('gönderilemedi:', type(ex).__name__)
    return n


def main():
    o = tg.ozel_anahtar()
    A = oku(ADAY, o, {'ciftler': {}, 'son_arama': None})
    K = oku(KARAR, o, {})
    n_u = uygula(o, A, K)
    n_a = 0
    if A.get('son_arama') != dt.date.today().isoformat() or '--ara' in sys.argv:
        n_a = ara(o, A, K)
    n_g = gonder(o, A, K, os.environ.get('TG_BOT_TOKEN'))
    open(ADAY, 'wb').write(tg.sifrele(A, o))
    print(f'onaylanan uygulandı: {n_u} · yeni aday: {n_a} · soruldu: {n_g} · bekleyen: '
          f'{sum(1 for a, x in A["ciftler"].items() if a not in K)}')


if __name__ == '__main__':
    main()
