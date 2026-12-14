#!/usr/bin/env python3
"""Her sabah rakip özetini Telegram'a gönderir (Claude kullanmaz, GitHub'da ücretsiz çalışır).

Veri: data/degisim.bin (gecmis.py her gün katalogla birlikte üretir).
Gereken depo sırları: MUBBO_SIFRE, TG_BOT_TOKEN (BotFather'dan alınan anahtar). TG_CHAT_ID isteğe bağlı: yoksa bota en son yazan sohbete gider.
TG_BOT_TOKEN yoksa hiçbir şey göndermeden çıkar.
Kullanım: python3 scripts/telegram_ozet.py [--dene]   (--dene: göndermez, mesajı ekrana yazar)
"""
import html, json, os, sys, urllib.parse, urllib.request
import datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tg_eslestir as t
from takip import TAKIP
from artifact_tel import aksesuar

DATA = t.DATA
SITE = 'https://mubbo1.github.io/mubbo-analiz/'
AY = ['', 'Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık']


def tl(v):
    return f'{v:,.0f}'.replace(',', '.') + ' ₺' if v is not None else '—'


def gun(s):
    d = dt.date.fromisoformat(s); return f'{d.day} {AY[d.month]}'


def kisa(s, n=48):
    s = ' '.join((s or '').split()); return s if len(s) <= n else s[:n - 1] + '…'


def e(s):
    return html.escape(str(s), quote=False)


GUNLER = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar']


def say(n):
    return f'{n:,}'.replace(',', '.')


def kac_kez(liste, n, marka_basi=2):
    """Aynı markadan en fazla 2 ürün (tek marka listeyi doldurmasın)"""
    out, sy = [], {}
    for x in liste:
        if sy.get(x['m'], 0) >= marka_basi: continue
        sy[x['m']] = sy.get(x['m'], 0) + 1; out.append(x)
        if len(out) >= n: break
    return out


def link(x, n=40):
    return f'<a href="{e(x["l"])}">{e(kisa(x["u"], n))}</a>'


def mesaj():
    """Sade günlük rapor: önce 4 satırlık özet, sonra yalnız önemli olanlar."""
    o = t.ozel_anahtar(); d = t.coz(os.path.join(DATA, 'degisim.bin'), o)
    gl = d.get('gunluk') or [{}]; son = gl[-1]; gun_ = d['tarih']
    sup = set(d.get('supheli') or [])
    bugun = (dt.datetime.utcnow() + dt.timedelta(hours=3)).date()
    veri = dt.date.fromisoformat(gun_)
    s = [f'<b>📊 Rakip Raporu · {bugun.day} {AY[bugun.month]} {GUNLER[bugun.weekday()]}</b>']
    gecikme = (bugun - veri).days
    if gecikme > 1:
        s.append(f'⚠️ <b>Rakip siteleri {gecikme - 1} gündür taranamadı.</b> Aşağıdaki rakamlar {gun(gun_)} tarihli; tarama düzelince güncel rapor gelir.')
    s += ['', f'<b>{"Dün" if gecikme <= 1 else gun(gun_)} rakiplerde:</b>',
          f'• {son.get("dus", 0)} ürün indirime girdi, {son.get("art", 0)} ürüne zam geldi',
          f'• {son.get("yeni", 0)} yeni ürün eklendi, {son.get("bitti", 0)} ürün tükendi']
    # toplu kampanya
    tp = [x for x in d.get('toplu', []) if x['gun'] == gun_]
    if tp:
        s += ['', '<b>📣 Kampanya başlatanlar</b>']
        for x in tp:
            if x['tur'] == 'tek':
                s.append(f'• {e(x["m"])}: {x["n"]} ürünü {tl(x["fiyat"])} yaptı')
            else:
                s.append(f'• {e(x["m"])}: {x["n"]} ürüne ortalama %{abs(x["orta"]):.0f} {"indirim" if x["tur"] == "dus" else "zam"}')
    # en çok satanlar
    try:
        st = t.coz(os.path.join(DATA, 'satis_toplu.bin'), o); gg = [g for g in st['gunler'] if g]
        sg = sorted([x for x in gg[-1] if x['marka'] not in sup and x['marka'] not in ('Tudors', 'Tommylife', 'Aura Moda')], key=lambda x: -x['adet'])[:5]
        if sg:
            s += ['', '<b>🏆 En çok satan rakipler</b> (stoktaki azalmaya göre tahmin)']
            for i, x in enumerate(sg, 1):
                s.append(f'{i}. <b>{e(x["marka"])}</b>: yaklaşık {say(x["adet"])} adet sattı')
                en = next((y for y in (x.get('en_cok') or []) if not aksesuar(y[0])), None)
                if en and en[0]:
                    s.append(f'    En çok satan ürünü: {e(kisa(en[0], 40))} ({tl(en[2])})')
    except Exception as ex:
        print('satış okunamadı:', ex)
    # indirim / zam
    dus = kac_kez([x for x in d.get('dus', []) if x.get('tarih') == gun_], 5)
    if dus:
        s += ['', '<b>🔻 En büyük indirimler</b>']
        s += [f'• {e(x["m"])}: {link(x)}\n    {tl(x["onceki"])} → <b>{tl(x["yeni"])}</b> (%{abs(x["yuzde"]):.0f} indirim)' for x in dus]
    art = kac_kez([x for x in d.get('art', []) if x.get('tarih') == gun_], 3)
    if art:
        s += ['', '<b>🔺 En büyük zamlar</b>']
        s += [f'• {e(x["m"])}: {link(x)}\n    {tl(x["onceki"])} → <b>{tl(x["yeni"])}</b> (%{abs(x["yuzde"]):.0f} zam)' for x in art]
    bl = [s]
    # kâr alarmı
    try:
        import kar as K
        tk = t.coz(os.path.join(DATA, 'tg_takip.bin'), o); fiy = tk.get('fiyat') or {}; esik = tk.get('alarm')
        if fiy and esik is not None:
            L = t.coz(os.path.join(DATA, 'tg_liste.bin'), o)
            sinir = (dt.datetime.utcnow() - dt.timedelta(days=3)).isoformat()
            al = []
            for r in L:
                if r.get('grup') or r['id'] not in fiy or str(r.get('tarih', '')) < sinir: continue
                rk = K.rakip_fiyat(r); sf = K.oneri(fiy[r['id']], rk); net, yz = K.kar(fiy[r['id']], sf)
                if yz >= esik: al.append((yz, net, sf, r, rk))
            if al:
                bl.append([f'<b>💸 Kârlı yeni toptancı ürünleri</b> (kâr oranı %{esik} üstü)'] +
                          [f'• {e(r["toptanci"])}: <a href="{e(r["post"])}">{e(kisa(r.get("ozet") or (r.get("metin") or "").strip().split(chr(10))[0] or "ürün", 40))}</a>\n    Alış {tl(fiy[r["id"]])}, satış {tl(sf)} → <b>{tl(net)} kâr</b>'
                           for yz, net, sf, r, rk in sorted(al, key=lambda x: -x[1])[:5]])
    except Exception as ex:
        print('kâr alarmı:', ex)
    # stok + yeni
    s = []
    hz = kac_kez(d.get('hizli', []), 5)
    if hz:
        s += ['<b>⏳ Rakipte tükenmek üzere</b> (çok satıyor, stoğu az)']
        s += [f'• {e(x["m"])}: {link(x)} {tl(x["f"])}\n    {x["stok"]:.0f} adet kaldı, günde {x["gunluk"]:.0f} satıyor' for x in hz]
    ys = d.get('yeni_son', [])
    if ys:
        my = {}
        for x in ys: my[x['m']] = my.get(x['m'], 0) + 1
        s += ['', '<b>🆕 Yeni ürün ekleyenler</b>', ', '.join(f'{e(m)} {n}' for m, n in sorted(my.items(), key=lambda z: -z[1])[:6])]
    s += ['', f'<a href="{SITE}">Tüm ayrıntılar sitede →</a>']
    bl.append(s)
    out, cur = [], ''
    for b in bl:
        txt = '\n'.join(b)
        if cur and len(cur) + len(txt) + 2 > 3900:
            out.append(cur); cur = txt
        else:
            cur = (cur + '\n\n' + txt) if cur else txt
    if cur: out.append(cur)
    return out


def main(uret=None):
    mlar = (uret or mesaj)()
    if '--dene' in sys.argv:
        print('\n\n=====\n\n'.join(mlar)); print([len(m) for m in mlar]); return
    tok, chat = os.environ.get('TG_BOT_TOKEN'), os.environ.get('TG_CHAT_ID')
    if not tok:
        print('TG_BOT_TOKEN sırrı tanımlı değil; mesaj gönderilmedi.'); return
    yol = os.path.join(DATA, 'tg_sohbet.bin'); o = t.ozel_anahtar()
    if not chat:   # sohbet numarası: önce kayıtlı (şifreli) dosyadan, yoksa bota en son yazan kişiden
        up = json.load(urllib.request.urlopen(f'https://api.telegram.org/bot{tok}/getUpdates', timeout=30)).get('result', [])
        ids = [(u.get('message') or u.get('my_chat_member') or {}).get('chat', {}).get('id') for u in up]
        ids = [i for i in ids if i]
        if ids:
            chat = ids[-1]
            try:
                eski = t.coz(yol, o).get('chat') if os.path.exists(yol) else None
            except Exception:
                eski = None
            if eski != chat:
                open(yol, 'wb').write(t.sifrele({'chat': chat}, o))
        elif os.path.exists(yol):
            chat = t.coz(yol, o).get('chat')
        if not chat:
            print('Bota henüz kimse yazmadı: Telegram\'da bota /start yazın.'); return
    for m in mlar:
        veri = urllib.parse.urlencode({'chat_id': chat, 'text': m, 'parse_mode': 'HTML', 'disable_web_page_preview': 'true'}).encode()
        r = json.load(urllib.request.urlopen(f'https://api.telegram.org/bot{tok}/sendMessage', veri, timeout=30))
        print('gönderildi' if r.get('ok') else r)


if __name__ == '__main__':
    main()
