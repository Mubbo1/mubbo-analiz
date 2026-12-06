#!/usr/bin/env python3
"""Rakip karnesi puanlarını her gün güncel verilerden yeniden hesaplar (Claude kullanmaz, ücretsizdir).

Beş kriter, her biri 1-5 arası; puan, markanın o ölçümde bütün rakipler içindeki sırasından gelir:
- Ürün çeşitliliği: sitedeki stoktaki ürün sayısı (günlük katalog taraması)
- Fiyat avantajı: t-shirt medyan fiyatı ve en ucuz jean (katalog) + ücretsiz kargo eşiği (ilk araştırma); ucuz olan yüksek puan
- Kanal gücü: şu an yayındaki reklam sayısı (Meta Reklam Kütüphanesi) + fiziksel mağaza sayısı (ilk araştırma)
- Sosyal medya: Instagram takipçisi ve etkileşim oranı (günlük sosyal tarama)
- Müşteri memnuniyeti: Şikayetvar marka puanı ve takipçi başına şikâyet
Çıktı: data/puanlar.bin, data/puan_gerekce.bin, data/olcumler.bin (şifreli). Sabit ölçümler (mağaza, kargo eşiği)
olcumler.bin içindeki ilk araştırmadan korunur.
"""
import glob, json, os, re, statistics, sys
import datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tg_eslestir as tg

DATA = tg.DATA
KRITER = ['Fiyat avantajı', 'Ürün çeşitliliği', 'Kanal gücü', 'Sosyal medya', 'Müşteri memnuniyeti']
TSHIRT = re.compile(r't-?shirt|tişört|tisort', re.I)
JEAN = re.compile(r'\bjean|\bkot\b|denim', re.I)
HARIC = re.compile(r'polo|sweat|takım|şort|sort|bermuda|ceket|gömlek|mont|elbise|etek', re.I)


def n0(x):
    return f'{int(round(x)):,}'.replace(',', '.')


def sira_puani(deg, ters=False):
    """{marka: değer} -> {marka: (puan 1-5, sıra, toplam)}; ters=True ise küçük değer iyi"""
    l = sorted(deg.items(), key=lambda x: x[1], reverse=not ters)
    n = len(l); out = {}
    for i, (m, _) in enumerate(l):
        # eşit değerler aynı sırayı alır
        j = next(k for k, (_, v) in enumerate(l) if v == deg[m])
        pct = 1 - j / max(1, n - 1) if n > 1 else 1
        out[m] = (1 + min(4, int(pct * 5)), j + 1, n)
    return out


def main():
    o = tg.ozel_anahtar()
    bugun = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=3)).date().isoformat()
    eski_p = tg.coz(os.path.join(DATA, 'puanlar.bin'), o)
    import yeni_urun as yu
    ana = ['Ketench', 'Ferell Moda', 'Semih Kurtulmuş']   # karnede önce üç ana rakip
    markalar = ana + [m for m, _ in yu.RAKIPLER if m not in ana]   # şu an takip edilen bütün rakipler
    eski_ol = tg.coz(os.path.join(DATA, 'olcumler.bin'), o)
    sabit = {(x['marka'], x['olcum']): x for x in eski_ol if x['olcum'] in ('Fiziksel mağaza', 'Ücretsiz kargo eşiği')}

    # katalog
    kd = json.load(open(os.path.join(DATA, 'katalog_durum.json')))['markalar']
    urun = {v['marka']: v['urun'] for v in kd.values() if v.get('urun')}
    tsh, jean = {}, {}
    for f in glob.glob(os.path.join(DATA, 'katalog', '*.bin')):
        try:
            rows = tg.coz(f, o)
        except Exception:
            continue
        if not rows:
            continue
        m = rows[0]['m']
        t = [r['f'] for r in rows if r.get('f') and TSHIRT.search(r['u']) and not HARIC.search(r['u'])]
        j = [r['f'] for r in rows if r.get('f') and JEAN.search(r['u']) and not re.search(r'ceket|gömlek|şort|sort', r['u'], re.I)]
        if len(t) >= 3:
            tsh[m] = statistics.median(t)
        if len(j) >= 2:
            jean[m] = min(j)
    # reklam
    try:
        rk = tg.coz(os.path.join(DATA, 'reklam_aktif.bin'), o)
    except Exception:
        rk = {}
    reklam = {m: v['n'] for m, v in rk.items()}
    # sosyal (en yeni gün)
    sg = sorted(glob.glob(os.path.join(DATA, 'sosyal', '*.bin')))
    ig, etk, sos_tarih = {}, {}, None
    if sg:
        s = tg.coz(sg[-1], o); sos_tarih = s.get('tarih')
        for h in s.get('hesaplar', []):
            if h.get('platform') == 'instagram' and h.get('takipci'):
                ig[h['marka']] = h['takipci']
                if h.get('etkilesim') is not None:
                    etk[h['marka']] = h['etkilesim']
    # şikayet
    try:
        sk = tg.coz(os.path.join(DATA, 'sikayet_durum.bin'), o)
    except Exception:
        sk = {'markalar': []}
    sv_puan, sv_say, sv_tarih = {}, {}, sk.get('tarih')
    for x in sk.get('markalar', []):
        if x.get('puan') is not None and x.get('degerlendirme', 0) >= 3:
            sv_puan[x['marka']] = x['puan']
        if x.get('sikayet') is not None:
            sv_say[x['marka']] = x['sikayet']

    def kapsam(d):
        return {m: v for m, v in d.items() if m in markalar}

    urun, tsh, jean, reklam, ig, etk, sv_puan = map(kapsam, (urun, tsh, jean, reklam, ig, etk, sv_puan))
    kargo = {m: sabit[(m, 'Ücretsiz kargo eşiği')]['deger'] for m in markalar
             if (m, 'Ücretsiz kargo eşiği') in sabit and isinstance(sabit[(m, 'Ücretsiz kargo eşiği')]['deger'], (int, float))}
    magaza = {m: sabit[(m, 'Fiziksel mağaza')]['deger'] for m in markalar
              if (m, 'Fiziksel mağaza') in sabit and isinstance(sabit[(m, 'Fiziksel mağaza')]['deger'], (int, float))}
    sik_oran = {m: sv_say[m] / ig[m] * 100000 for m in markalar if m in sv_say and m in ig and ig[m] > 0}

    P = {k: sira_puani(v, t) for k, v, t in [
        ('urun', urun, False), ('tsh', tsh, True), ('jean', jean, True), ('kargo', kargo, True),
        ('reklam', reklam, False), ('magaza', magaza, False), ('ig', ig, False), ('etk', etk, False),
        ('svp', sv_puan, False), ('sko', sik_oran, True)]}

    def ort(parcalar):
        l = [(P[k][m][0], w) for k, m, w in parcalar if m in P[k]]
        if not l:
            return None
        return max(1, min(5, round(sum(p * w for p, w in l) / sum(w for _, w in l))))

    def sira(k, m):
        p = P[k].get(m)
        return f' ({p[2]} rakip içinde {p[1]}.)' if p else ''

    puanlar, gerekce, olc = [], [], []
    eski_pm = {x['marka']: x for x in eski_p}
    for m in markalar:
        row = {'marka': m}
        # Ürün çeşitliliği
        row['Ürün çeşitliliği'] = ort([('urun', m, 1)])
        g_u = (f'Sitede şu an stokta {n0(urun[m])} ürün var' + sira('urun', m) + '.') if m in urun else 'Güncel katalog verisi yok.'
        # Fiyat
        row['Fiyat avantajı'] = ort([('tsh', m, 2), ('jean', m, 2), ('kargo', m, 1)])
        p = []
        if m in tsh: p.append(f'T-shirt medyan fiyatı {n0(tsh[m])} TL' + sira('tsh', m))
        if m in jean: p.append(f'en ucuz jean {n0(jean[m])} TL' + sira('jean', m))
        if m in kargo: p.append(f'ücretsiz kargo {n0(kargo[m])} TL üstü')
        g_f = (', '.join(p) + '. Ucuz olan yüksek puan alır.') if p else 'Karşılaştırılabilir fiyat verisi yok.'
        # Kanal
        row['Kanal gücü'] = ort([('reklam', m, 2), ('magaza', m, 1)])
        p = []
        if m in reklam: p.append(f'şu an {reklam[m]} reklamı yayında' + sira('reklam', m))
        if m in magaza: p.append(f'{magaza[m]} fiziksel mağaza' if magaza[m] else 'fiziksel mağaza yok')
        g_k = (', '.join(p).capitalize() + '.') if p else 'Reklam ve mağaza verisi yok.'
        # Sosyal
        row['Sosyal medya'] = ort([('ig', m, 2), ('etk', m, 1)])
        p = []
        if m in ig: p.append(f'Instagram {n0(ig[m])} takipçi' + sira('ig', m))
        if m in etk: p.append(f'etkileşim oranı %{etk[m]:.2f}' + sira('etk', m))
        g_s = (', '.join(p) + '.') if p else 'Sosyal medya verisi yok.'
        # Memnuniyet
        row['Müşteri memnuniyeti'] = ort([('svp', m, 1), ('sko', m, 1)])
        p = []
        if m in sv_puan: p.append(f'Şikayetvar marka puanı {sv_puan[m]}/100' + sira('svp', m))
        if m in sv_say: p.append(f'toplam {n0(sv_say[m])} şikâyet' + (f', 100 bin takipçi başına {sik_oran[m]:.0f}' if m in sik_oran else ''))
        g_m = (', '.join(p) + '.') if p else 'Şikayetvar kaydı bulunamadı.'
        if all(row[k] is None for k in KRITER):
            continue   # artık takip edilmeyen marka (hiç güncel veri yok)
        # veri yoksa eski puanı koru
        for k in KRITER:
            if row[k] is None:
                row[k] = eski_pm.get(m, {}).get(k)
        puanlar.append(row)
        for k, g in zip(KRITER, [g_f, g_u, g_k, g_s, g_m]):
            gerekce.append({'marka': m, 'kriter': k, 'puan': row[k], 'gerekce': g})

        def ol(k, olcum, deg, birim, kaynak):
            if deg is not None:
                olc.append({'marka': m, 'kriter': k, 'olcum': olcum, 'deger': round(deg, 2) if isinstance(deg, float) else deg, 'birim': birim, 'kaynak': kaynak})
        ol('Ürün çeşitliliği', 'Stoktaki ürün sayısı', urun.get(m), 'adet', f'Günlük katalog taraması ({bugun})')
        ol('Fiyat avantajı', 'T-shirt medyan fiyat', tsh.get(m), 'TL', f'Katalog ({bugun})')
        ol('Fiyat avantajı', 'Jean fiyatı (en düşük)', jean.get(m), 'TL', f'Katalog ({bugun})')
        if (m, 'Ücretsiz kargo eşiği') in sabit: olc.append(sabit[(m, 'Ücretsiz kargo eşiği')])
        ol('Kanal gücü', 'Yayındaki reklam', reklam.get(m), 'adet', f"Meta Reklam Kütüphanesi ({str(rk.get(m, {}).get('t', ''))[:10]})")
        if (m, 'Fiziksel mağaza') in sabit: olc.append(sabit[(m, 'Fiziksel mağaza')])
        ol('Sosyal medya', 'Instagram takipçi', ig.get(m), 'kişi', f'Instagram ({sos_tarih})')
        ol('Sosyal medya', 'Instagram etkileşim oranı', etk.get(m), '%', f'Instagram ({sos_tarih})')
        ol('Müşteri memnuniyeti', 'Şikayetvar marka puanı', sv_puan.get(m), '/100', f'Şikayetvar ({sv_tarih})')
        ol('Müşteri memnuniyeti', 'Şikayetvar toplam şikayet', sv_say.get(m), 'adet', f'Şikayetvar ({sv_tarih})')

    for ad, veri in (('puanlar', puanlar), ('puan_gerekce', gerekce), ('olcumler', olc)):
        open(os.path.join(DATA, ad + '.bin'), 'wb').write(tg.sifrele(veri, o))
    json.dump({'tarih': bugun, 'kaynak': {'katalog': bugun, 'sosyal': sos_tarih, 'sikayet': sv_tarih}},
              open(os.path.join(DATA, 'puan_durum.json'), 'w'))
    degisen = sum(1 for r in puanlar for k in KRITER if r[k] != eski_pm.get(r['marka'], {}).get(k))
    print('puanlandı:', len(puanlar), 'marka; değişen puan:', degisen)


if __name__ == '__main__':
    main()
