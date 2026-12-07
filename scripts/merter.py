#!/usr/bin/env python3
"""Merter alışveriş rehberi: hangi toptancı, ne satıyor, hangi rakipler oradan alıyor (kanıtıyla).

İki tür kanıt:
- isim: rakibin ürün adında toptancının markası geçiyor (ör. Ferell "We11 Boyfriend Kot"). Sayılar her gün katalogdan yeniden hesaplanır.
- foto: Telegram toptancısının paylaştığı fotoğraf ile rakipteki ürün aynı çekim/aynı ürün (elle tek tek kontrol edildi, data/merter_kanit.json).
Adres ve iletişim bilgileri firmaların kendi sitelerinden / harita kayıtlarından alındı (2 Aralık 2026); konumlar Google Haritalar kayıtlarından (7 Aralık 2026, data/merter_konum.json, telefonla eşleştirildi).
Çıktı: data/merter.bin (şifreli) — site "Merter" sayfası okur.
"""
import base64, glob, io, json, os, re, sys, collections
import datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tg_eslestir as tg
from artifact_tel import tur as urun_turu
from PIL import Image

DATA = tg.DATA

TOPTANCI = [
    {'k': 'we11', 'ad': 'WE11', 'tur': ['pantolon'], 'ne': 'Kot ve kumaş pantolon, baggy, boyfriend jean',
     'neden': "Ferell Moda'nın pantolon ve kotlarının büyük kısmı \"We11\" adıyla satılıyor; By London, Bytagayman, Papel, NOMARC ve Semih Kurtulmuş'ta da aynı ad geçiyor. Sitesinde \"sadece toptan satış yapan firmamız\" yazıyor.",
     'adres': 'M. Nesih Özmen Mah. Savaş Cad. No:39/1, Merter – Güngören', 'tel': '+90 501 367 95 11', 'wa': '905013679511',
     'ig': 'we11eleven', 'site': 'https://www.we11.com.tr/hakkimizda', 'isim': r'\bwe ?11\b|\bw11\b'},
    {'k': 'marrakech', 'ad': 'Marrakech', 'tur': ['pantolon', 'ust'], 'ne': 'Duble paça kumaş pantolon, fitilli/ottoman gömlek ve takım',
     'neden': "Ferell Moda'nın kumaş pantolon ve ottoman gömleklerinde \"Marrakech\" adı geçiyor; Papel Giyim'de de var. WE11 ile aynı binada (Savaş Cad. 39), tek durakta ikisine bakabilirsin.",
     'adres': 'M. Nesih Özmen Mah. Savaş Cad. No:39 D:B, Merter – Güngören', 'tel': '+90 546 505 32 53', 'wa': '905465053253',
     'ig': 'marrakech.com.tr', 'site': 'https://marrakech.com.tr/', 'isim': r'marr?[ae]kech|\bmrkch', 'not': 'Sitesinde toptan bilgisi yok; mağazada toptan fiyat sor.'},
    {'k': 'giesto', 'ad': 'Giesto', 'tur': ['ust', 'pantolon', 'ayakkabi'], 'ne': 'Modal/keten gömlek, keten pantolon, triko ayakkabı',
     'neden': "Ferell Moda'da \"Giesto\" adıyla 120'den fazla ürün var (gömlekler ve triko ayakkabılar dahil); UTT Basic'te de satılıyor. Merter'de tasarım ve üretimi kendi yapan, ihracat yapan bir firma.",
     'adres': 'Mehmet Nesih Özmen Mah. Akçay Sok. No:18, Güngören (Merter metrosuna ~1 km)', 'tel': '+90 212 706 93 21',
     'ig': 'giesto.official', 'site': 'https://giesto.com', 'isim': r'\bgiesto\b|\bgies\b', 'not': 'Eski adresi Güldalı Sok. 15D; harita kaydı taşındığını söylüyor.'},
    {'k': 'vamos', 'ad': 'Vamos', 'tur': ['ust'], 'ne': 'Basic sweat, tişört, yıkamalı sweat, jean',
     'neden': "Ferell Moda'nın sweat ve tişörtlerinin önemli kısmı \"Vamos\" adıyla satılıyor. Merter merkezli, toptanla başlamış, bir toptan satış noktası var.",
     'adres': 'Merter (toptan noktasının tam adresini telefonla sor)', 'tel': '0850 309 95 18', 'site': 'https://vamosclo.com/pages/hakkimizda',
     'isim': r'\bvamos\b'},
    {'k': 'antioch', 'ad': 'Antioch', 'tur': ['ust', 'pantolon'], 'ne': 'Premium kumaş pantolon, tencel ceket, trençkot, mont',
     'neden': "Ferell Moda'nın pahalı ceket ve pantolonlarında \"Antioch\" adı geçiyor; aynı trençkot Ketench ve Semih Kurtulmuş'ta da satılıyor (Semih'te ANT koduyla).",
     'adres': 'Metropol Center No:31B, Gen. Ali Rıza Gürcan Cd., Güngören (Merter metrosuna 3 dk)', 'tel': '0530 931 10 20', 'wa': '905359769292',
     'site': 'https://www.antiochmen.com/pages/magaza', 'isim': r'antioch|antıoch', 'not': 'Burası perakende mağazası; toptan için WhatsApp\'tan sor.'},
    {'k': 'hawkkingtoptan', 'ad': 'Hawkking', 'tur': ['ust', 'pantolon'], 'ne': 'Basic sweat, yarım fermuar, selanik triko, kumaş pantolon, kadife gömlek',
     'neden': "Telegram'da attığı ürünlerin aynı çekim fotoğrafları Ketench, Lazzy ve Torias Man'de satılıyor (fotoğraflar tek tek karşılaştırıldı).",
     'tel': '+90 545 258 32 94', 'wa': '905452583294', 'tel2': '+90 535 521 19 06', 'tg': 'hawkkingtoptan', 'kanal': 'hawkkingtoptan'},
    {'k': 'aspoll', 'ad': 'ASPOLL', 'tur': ['pantolon'], 'ne': 'Pileli, baggy, ispanyol paça kumaş pantolon',
     'neden': "Torias Man'in pileli ve baggy pantolonları ASPOLL'un fotoğraflarıyla aynı (adında \"Asp\" bile geçiyor); Papel Giyim'in balon pantolonu da buradan.",
     'tg': '+Dbdwk4I7aPQ2MzZk', 'kanal': 'Dbdwk4I7aPQ2MzZk'},
    {'k': 'habbee', 'ad': 'Habbee', 'tur': ['ust'], 'ne': 'Basic hoodie, fermuarlı kapüşonlu, sweat, takım',
     'neden': "Semih Kurtulmuş'un fermuarlı kapüşonlu sweat'i ve No 362 Clo'nun hoodie'leri Habbee'nin aynı çekim fotoğraflarıyla satılıyor.",
     'kanal': 'HabbeeUnisex'},   # Telegram kanalı Kasım 2026'da kapandı
    {'k': 'quiikmaxx', 'ad': 'Quik-Max', 'tur': ['ust', 'pantolon'], 'ne': 'Sweat, örme kazak, kumaş takım',
     'neden': "Lazzy Shoes & Wear'in birkaç ürünü ve Ketench'in oversize sweat'i Quik-Max'in aynı çekim fotoğraflarıyla satılıyor.",
     'tg': 'quiikmaxx', 'kanal': 'quiikmaxx'},
    {'k': 'hector', 'ad': 'Hector Merter', 'tur': ['ust', 'pantolon'], 'ne': 'Triko kazak, polo yaka, kumaş pantolon',
     'neden': 'Fotoğrafları Google görsel aramada onlarca butik sitesi, Trendyol ve Hepsiburada mağazasında birebir aynı çıkıyor; triko ve gömlek yaka kazakta en çok dağıtılan toptancılardan.',
     'tel': '+90 551 658 06 44', 'wa': '905516580644', 'tel2': '+90 530 726 16 44', 'ig': 'hectormerter', 'tg': 'hectormerter', 'kanal': 'hectormerter'},
    {'k': 'quickmen', 'ad': 'QUICKMEN', 'tur': ['ust'], 'ne': 'Selanik gömlek, süet gömlek, ceket',
     'neden': 'Merter\'de mağazaları var, 5\'li seri (S–XXL) satıyor. Rakiplerde aynı ürününe rastlamadım.',
     'tel': '+90 545 820 50 50', 'wa': '905458205050', 'tg': 'quick_menn', 'kanal': 'quick_menn'},
]

BAG = {'Habbe Originals': 'Habbee', 'Hector Premium': 'Hector Merter'}
EK = {'Pabellon': {'tg': 'PABELLONWEAR', 'kanal': 'PABELLONWEAR'}}


PAZAR = re.compile(r'(trendyol|hepsiburada|pttavm|ciceksepeti|idefix|instagram|tiktok|boyner|lcw)\.com')
YABANCI_SITE = re.compile(r'\.(de|fr|es|it|nl|uk|ua|ru|kr|au|nz)(/|$)|umoleu|aboutyou|dhgate')


def urun_sayfasi(u):
    """Link tek bir ürünü mü açıyor? Ana sayfa, kategori, koleksiyon, liste ya da mağaza sayfası değil."""
    from urllib.parse import urlparse
    p = urlparse(u); yol = p.path.strip('/')
    if YABANCI_SITE.search(p.netloc + '/'):
        return False
    if not yol or '/' not in yol and not re.search(r'[-_]', yol) and 'instagram' not in p.netloc:
        return False
    if re.search(r'(^|/)(collections|category|kategori|liste|cok-satanlar|dis-giyim|kumas-pantolon)(/|$)|urunler\.php|-c-\d+|xc-\d+', yol):
        return False
    if 'instagram.com' in p.netloc and not re.search(r'(^|/)(p|reel)/', yol):
        return False
    if 'trendyol.com' in p.netloc and not re.search(r'-p-\d+', yol):
        return False
    if 'hepsiburada.com' in p.netloc and not re.search(r'-pm?-[A-Z0-9]+', yol):
        return False
    return True


def temiz_link(u):
    from urllib.parse import urlparse
    p = urlparse(u)
    if 'instagram.com' in p.netloc:   # takip parametreleri olmadan gönderi linki
        m = re.search(r'/(p|reel)/([A-Za-z0-9_-]+)', p.path)
        return f'https://www.instagram.com/{m.group(1)}/{m.group(2)}/' if m else u
    if 'trendyol.com' in p.netloc:   # yabancı dil öneki ve takip parametreleri olmadan Türkçe ürün sayfası
        yol = re.sub(r'^/(en|bg|ro|de|ar|ru|az)/', '/', p.path)
        return 'https://www.trendyol.com' + yol
    return u


def urun_kimlikleri(o):
    """Telegram gönderisi -> Kâr analizindeki ürün kimliği (aynı ürünün 3 dakika içindeki gönderileri tek ürün,
    tg_grupla'nın birleştirdiği tekrar/renk gönderileri de ana ürüne bağlanır; Kâr analizi fiyatı bu kimlikle saklar)."""
    from datetime import datetime
    posts = []
    for f in json.load(open(os.path.join(DATA, 'tg_parcalar.json'))):
        posts += tg.coz(os.path.join(DATA, 'tg', f[:-5] + '.bin'), o)
    posts = list({(p['kanal'], p['id']): p for p in posts}.values())
    zt = lambda p: datetime.fromisoformat(p['tarih']).timestamp() if p.get('tarih') else 0
    posts.sort(key=lambda p: (p['kanal'], p['id']))
    gr = []
    for p in posts:
        if gr and gr[-1][-1]['kanal'] == p['kanal'] and abs(zt(p) - zt(gr[-1][-1])) <= 180:
            gr[-1].append(p)
        else:
            gr.append([p])
    ana = {r['id']: r.get('grup') or r['id'] for r in tg.coz(os.path.join(DATA, 'tg_liste.bin'), o)}
    out = {}
    for g in gr:
        gid = g[0]['kanal'] + '-' + str(g[0]['id'])
        for p in g:
            out[f"{p['kanal']}/{p['id']}"] = ana.get(gid, gid)
    return out


def rehber():
    """data/merter_rehber.json (Google Haritalar puanı/yorumu, Instagram takipçisi, adres; 2 Aralık 2026) + rakip kanıtları"""
    eski = {t['ad']: t for t in TOPTANCI}
    out = []
    for r in json.load(open(os.path.join(DATA, 'merter_rehber.json'))):
        t = dict(r)
        e = eski.get(BAG.get(r['ad'], r['ad'])) or EK.get(r['ad']) or {}
        for k in ('isim', 'kanal', 'neden', 'tg', 'site', 'tel2'):
            if e.get(k) and not t.get(k):
                t[k] = e[k]
        out.append(t)
    return out


BOLGE = [
    ['Star Arena (Gülsever Sk. 24)', 'Toptan ve perakende AVM; Google\'da 1.300+ yorum'],
    ['Merter AVM (Kasım Sk. 41-45)', 'En çok ziyaret edilen toptan AVM; 2.100+ yorum'],
    ['Akçarşı (Nadide Cd. 15)', 'Büyük toptan çarşı; 800+ yorum'],
    ['Merter Toptan Tekstil (Gülsever Sk. 24-26)', 'Toptan mağazaların toplandığı blok; 540+ yorum'],
    ['Keresteciler Sitesi (Fidan / Nar / Karadal Sk.)', 'Kot ve pantolon imalatçıları burada yoğun'],
    ['VIP Çarşısı ve Merterium Çarşısı (Nar Sk.)', 'Erkek giyim showroomları'],
    ['Savaş Caddesi 35–39', 'WE11, Marrakech ve Vamos yan yana'],
    ['Güngören Sanayi Mahallesi', 'Merter\'in hemen yanı; erkek ayakkabı üreticileri burada (Trust, Sigotto, Divino, Selçuk Kundura)'],
    ['Gedikpaşa (Fatih)', 'İstanbul\'un asıl ayakkabı toptan bölgesi; Merter\'den metro/tramvayla 20 dk'],
    ['Aymakoop Ayakkabıcılar Sitesi (İkitelli)', 'Yüzlerce ayakkabı üreticisi tek yerde; klasik ve bot için en geniş seçenek'],
]


IPUCU = [
    'Saatler: hafta içi 08.00–19.00, cumartesi 08.00–13.00, pazar kapalı. Yeni mal sabah gelir; 09.00\'dan önce git.',
    'Çoğu yer seri satar (4\'lü ya da 5–6\'lı beden serisi). Tek beden alıp alamayacağını sor.',
    'Nakit ve yüksek adette genelde %5–10 ek indirim yapılıyor; pazarlık et.',
    'Fiyatın KDV dahil olup olmadığını mutlaka sor; Kâr analizindeki hesap KDV\'yi satıştan düşüyor.',
    'İlk alışta az al: kumaş, dikiş, fermuarı elle kontrol et. İade/değişim şartını yazılı iste.',
    'WE11 ve Marrakech aynı binada (Savaş Cad. 39); Giesto ve Antioch da yürüme mesafesinde.',
]
AYAKKABI = ('Rakiplerin ayakkabılarını hangi toptancıdan aldığını fotoğraf ya da ürün adıyla kesinleştiremedim; tek sağlam iz Giesto '
            '(Ferell Moda\'nın triko ayakkabıları "Giesto" adıyla satılıyor). Erkek ayakkabı üreticileri Merter\'in hemen yanındaki '
            'Güngören Sanayi Mahallesi\'nde toplanmış; daha geniş seçenek için Gedikpaşa ve İkitelli\'deki Aymakoop Ayakkabıcılar Sitesi var.')


def kucuk(b64, px=200, q=62):
    try:
        im = tg.img(b64).convert('RGB'); im.thumbnail((px, int(px * 1.35)))
        b = io.BytesIO(); im.save(b, 'WEBP', quality=q); return 'data:image/webp;base64,' + base64.b64encode(b.getvalue()).decode()
    except Exception:
        return None


KAT = [('Sweat / hoodie', r'sweat|hoodie|kap[uü][sş]on'), ('Eşofman / takım', r'e[sş]ofman|tak[ıi]m'), ('Tişört', r't-?shirt|ti[sş][oö]rt|\btee\b'),
       ('Polo', r'\bpolo\b'), ('Gömlek', r'g[oö]mlek|overshirt'), ('Triko / kazak', r'triko|kazak|h[ıi]rka|[oö]rme|selanik'),
       ('Jean', r'\bjean|\bkot\b|denim'), ('Pantolon', r'pantolon|jogger|baggy|pileli|chino|ispanyol'), ('Şort', r'[sş]ort\b|bermuda'),
       ('Mont / ceket / kaban', r'mont|ceket|kaban|parka|yelek|tren[cç]|bomber|deri ceket'), ('Ayakkabı', r'ayakkab|sneaker|bot\b|loafer')]


def kategori(*metinler):
    for t in metinler:
        t = (t or '').lower()
        for ad, rx in KAT:
            if re.search(rx, t):
                return ad
    return None


def urun_galerisi(o, U, UK, T, rows, sh):
    """Toptancının sattığı ürünler (site Merter sayfasında "Neler satıyor"): Telegram toptancısında kanaldaki son ürünler,
    markası rakiplerde geçen toptancıda rakiplerdeki o markalı ürünler. Kategori sayıları da (ürün yazısından; yazı yoksa
    rakiplerdeki en benzer ürünlerin adından). Ayrı dosya: data/merter_urun.bin (sayfa toptancı açılınca yükler)."""
    son = {r['id']: r for r in tg.sonuclar(o)}
    out = {}
    for t in T:
        kanal = t.get('kanal'); g = {'kat': collections.Counter(), 'urun': [], 'kaynak': ''}
        if kanal:
            gor = set(); hepsi = sorted((u for u in U.values() if u['kanal'] == kanal), key=lambda u: u['tarih'] or '', reverse=True)
            for u in hepsi:
                key = UK.get(u['post'].replace('https://t.me/', '').replace('/', '/', 1)) or u['id']
                if key in gor:
                    continue
                gor.add(key)
                r = son.get(u['id'], {})
                benz = [b.get('urun') for b in (r.get('benzer') or [])[:3]] if isinstance(r.get('benzer'), list) else []
                kat = kategori(r.get('ozet'), u.get('metin'), *benz)
                g['kat'][kat or 'Diğer'] += 1
                if len(g['urun']) < 30 and u.get('fotolar'):
                    g['urun'].append({'g': kucuk(u['fotolar'][0]), 'k': kat, 't': (u['tarih'] or '')[:10], 'p': u['post']})
            g['kaynak'] = 'tg'
        elif t.get('isim'):
            rx = re.compile(t['isim'], re.I); gor = set()
            for r in sorted((r for r in rows if rx.search(r['u']) and t['ad'].lower() not in r['m'].lower()), key=lambda r: r['u']):
                ad = re.sub(r'(?i)\s*-?\s*(siyah|beyaz|lacivert|gri|bej|krem|antrasit|haki|kahve|mavi|ekru|indigo|vizon)\b.*$', '', r['u'])
                g['kat'][kategori(r['u']) or 'Diğer'] += 1
                if ad.lower() in gor or not sh.get(r['l']) or len(g['urun']) >= 30:
                    continue
                gor.add(ad.lower())
                g['urun'].append({'g': sh[r['l']], 'k': kategori(r['u']), 'a': r['u'][:60], 'm': r['m'], 'f': r.get('f'), 'l': r['l']})
            g['kaynak'] = 'isim'
        if g['urun'] or g['kat']:
            g['kat'] = g['kat'].most_common()
            out[t['ad']] = g
    open(os.path.join(DATA, 'merter_urun.bin'), 'wb').write(tg.sifrele(out, o))
    print('ürün galerisi:', {k: len(v['urun']) for k, v in out.items()})


def _igp():
    """Instagram galerisi (tarayıcıdan alınmış son 12 paylaşım fotoğrafı; scripts/merter_ig.md) hangi parçada"""
    out = {}
    for k in range(6):   # 0-4 Instagram, 5 Google Haritalar fotoğrafları (Instagram'ı olmayanlar)
        p = os.path.join(DATA, f'merter_ig_{k}.bin')
        if os.path.exists(p):
            try:
                for a in tg.coz(p, tg.ozel_anahtar())['v']:
                    out[a] = k
            except Exception:
                pass
    return out


IGP = _igp() if os.environ.get('MUBBO_SIFRE') else {}
KONUM = json.load(open(os.path.join(DATA, 'merter_konum.json'))) if os.path.exists(os.path.join(DATA, 'merter_konum.json')) else {}


def main():
    o = tg.ozel_anahtar()
    rows = []
    for f in sorted(glob.glob(os.path.join(DATA, 'katalog', '*.bin'))):
        try:
            rows += tg.coz(f, o)
        except Exception as e:
            print('katalog okunamadı', f, e)
    KALDIR = {'Tudors', 'Tommylife', 'Aura Moda'}
    rows = [r for r in rows if r.get('l') and r.get('m') not in KALDIR and (r.get('f') or 0) >= 30
            and urun_turu(r['u']) != 'aksesuar' and not re.search(r'(?i)parf[üu]m|kolonya', r['u'])]
    K = {r['l']: r for r in rows}
    sh = {}
    for f in glob.glob(os.path.join(DATA, 'kimg', '*.bin')) + glob.glob(os.path.join(DATA, 'kimg_ek', '*.bin')):
        sh.update(tg.coz(f, o))
    U = {u['id']: u for u in tg.urunler(o)}
    kanit = json.load(open(os.path.join(DATA, 'merter_kanit.json')))
    son = collections.defaultdict(str); adet = collections.Counter()
    for u in U.values():
        son[u['kanal']] = max(son[u['kanal']], u['tarih'] or ''); adet[u['kanal']] += 1
    fiyat = collections.defaultdict(list)
    for u in U.values():
        for v in re.findall(r'(?i)adet fiyat[ıi]\s*:?\s*([\d.]+)', u['metin'] or ''):
            try:
                fiyat[u['kanal']].append(int(v.replace('.', '')))
            except ValueError:
                pass
    satici = json.load(open(os.path.join(DATA, 'merter_satici.json'))) if os.path.exists(os.path.join(DATA, 'merter_satici.json')) else {}
    fp = os.path.join(DATA, 'merter_foto.bin')
    foto = tg.coz(fp, o) if os.path.exists(fp) else {}
    ESIK = float(os.environ.get('MERTER_ESIK', '0.86'))
    sp = os.path.join(DATA, 'merter_sayfa.bin')
    sayfa = tg.coz(sp, o) if os.path.exists(sp) else {}
    UK = urun_kimlikleri(o)
    # benzerliği yüksek çıksa da fotoğraflara bakınca aynı ürün olmadığı görülenler
    ELE_SATICI = {('Quik-Max', 'uygunstil.com'), ('Quik-Max', 'mariamknitwear.shop'), ('Quik-Max', 'se.dhgate.com'), ('Quik-Max', 'kr.dhgate.com'),
                  ('Quik-Max', 'idefix.com'), ('Quik-Max', 'levella-boutique.com'), ('QUICKMEN', 'lcw.com'), ('Hector Premium', '@brand_shop_er')}
    ELE = {'Vamos|https://grimelange.com.tr/reinen-erkek-100-akrilik-bisiklet-yaka-oversize-triko-siyah-kazak', 'Hector Premium|https://instagram.com/p/DcedSbjx4F4/', 'Hawkking|https://vellaro.com.tr/urun/orgu-polo-triko/?attribute_pa_renk=ekru'}
    out = []
    for t in rehber():
        x = {k: v for k, v in t.items() if k not in ('isim', 'kanal')}
        kim = collections.Counter(); ornek = []
        if t.get('isim'):
            rx = re.compile(t['isim'], re.I)
            es = [r for r in rows if rx.search(r['u']) and t['ad'].lower() not in r['m'].lower()]
            kim.update(r['m'] for r in es)
            x['kanit'] = 'isim'
            per = collections.defaultdict(list)
            for r in es:
                if sh.get(r['l']):
                    per[r['m']].append(r)
            # her rakipten en çok 3 örnek, toplam 9
            for m, _ in kim.most_common():
                for r in per[m][:3]:
                    if len(ornek) < 9:
                        ornek.append({'m': m, 'u': r['u'], 'f': r.get('f'), 'l': r['l'], 'g': sh[r['l']]})
        if t.get('kanal'):
            x['kanit'] = 'foto' if any(k['tg'].rsplit('-', 1)[0] == t['kanal'] for k in kanit) else 'yok'
            for k in kanit:
                if k['tg'].rsplit('-', 1)[0] != t['kanal']:
                    continue
                r = K.get(k['link']); u = U.get(k['tg'])
                if not r or not u:      # rakipte artık stokta değil -> gösterme
                    continue
                kim[r['m']] += 1
                ornek.append({'m': r['m'], 'u': r['u'], 'f': r.get('f') if (r.get('f') or 0) < 20000 else None, 'l': r['l'], 'g': sh.get(r['l']),
                              't': kucuk(u['fotolar'][0]), 'p': u['post']})
            x['son'] = son[t['kanal']][:10]; x['adet'] = adet[t['kanal']]
            if fiyat[t['kanal']]:
                x['fiyat'] = [min(fiyat[t['kanal']]), max(fiyat[t['kanal']])]
        x['satan'] = []; tfo = {}
        for y in satici.get(t['ad'], []):
            post_ = y.get('post')
            y = {k: v for k, v in y.items() if k not in ('post', 'tu')}
            if y['k'] == 'foto':
                fr = foto.get(t['ad'] + '|' + y['u'])
                if not fr or fr.get('b') is None or fr['b'] < ESIK or (t['ad'] + '|' + y['u']) in ELE or (t['ad'], y['s']) in ELE_SATICI:   # %100 aynı olduğu doğrulanamayanı gösterme
                    continue
                if not urun_sayfasi(y['u']):      # ana sayfa / kategori / liste linki: başka ürünlere götürür
                    continue
                if fr.get('bs') is None or fr['bs'] < ESIK:
                    continue                      # linkin açtığı sayfadaki ürün fotoğrafı da aynı ürün olmalı
                sy = sayfa.get(y['u'], {})
                if sy.get('yok'):
                    continue                      # ürün kaldırılmış / başka sayfaya yönleniyor
                if sy.get('son'):
                    y['u'] = sy['son']
                    if y['tip'] == 'trendyol':    # ürün başka satıcıya taşındıysa yeni satıcının adı
                        y['s'] = sy['son'].split('trendyol.com/')[1].split('/')[0].replace('-', ' ').title()
                y['u'] = temiz_link(y['u'])
                if y['tip'] == 'trendyol' and len(y['s']) <= 5:   # adı bozuk okunduysa linkteki mağaza adından al
                    y['s'] = y['u'].split('trendyol.com/')[1].split('/')[0].replace('-', ' ').title()
                if fr['tf'] not in tfo:          # aynı toptancı fotoğrafı bir kez saklanır, satırlar sırasını tutar
                    tfo[fr['tf']] = len(tfo)
                y.update(sf='data:image/jpeg;base64,' + fr['sf'], ti=tfo[fr['tf']], b=fr['b'])
                if fr.get('fy'):
                    y['f'] = fr['fy']             # rakibin satış fiyatı (linkin açtığı sayfadan)
                if UK.get(post_):
                    y['uid'] = UK[post_]          # Kâr analizindeki aynı ürün (toptan fiyatı oradan gelir)
            x['satan'].append(y)
        x['tfo'] = ['data:image/jpeg;base64,' + k for k in tfo]
        kn = KONUM.get(t['ad'])
        if kn and kn.get('lat'):          # Google Haritalar kaydı (konum, harita linki; adres yoksa oradan)
            x['lat'], x['lon'], x['gurl'] = kn['lat'], kn['lon'], kn.get('url')
            if not x.get('adres') and kn.get('adres'):
                x['adres'] = kn['adres']; x['adres_kaynak'] = 'Google Haritalar'
        x['urun_var'] = bool(t.get('kanal') or t.get('isim'))
        if not x['urun_var'] and t['ad'] in IGP and not (IGP[t['ad']] == 5 and x.get('igp') is not None):
            x['igp'] = IGP[t['ad']]      # Instagram'daki son paylaşımlarının fotoğrafları data/merter_ig_<igp>.bin içinde
        x.setdefault('kanit', 'yok')
        x['kim'] = kim.most_common()
        x['ornek'] = ornek
        out.append(x)
    urun_galerisi(o, U, UK, rehber(), rows, sh)
    veri = {'tarih': (dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(hours=3)).date().isoformat(), 'toptanci': out, 'ipucu': IPUCU, 'ayakkabi': AYAKKABI, 'bolge': BOLGE}
    open(os.path.join(DATA, 'merter.bin'), 'wb').write(tg.sifrele(veri, o))
    for x in out:
        print(x['ad'], x.get('kanit'), x['kim'][:6], len(x['ornek']))
    print('merter.bin', os.path.getsize(os.path.join(DATA, 'merter.bin')) // 1024, 'KB')


if __name__ == '__main__':
    main()
