#!/usr/bin/env python3
"""Rakip sitesinden kalkan ya da stoğu biten ürünleri sitenin diğer bölümlerinden de çıkarır.

Katalog (data/katalog/*.bin) her taramada yalnız stoktaki ürünlerle yeniden yazılır. Bu betik, katalogda artık olmayan
ürünleri şunlardan siler (yalnız o gün sitesi sorunsuz okunan markalar için; okunamayan markaya dokunulmaz):
- Yeni ürünler listesi (data/yeni_urunler.bin)
- Telegram toptancı ürünlerinin "rakipte aynısı / benzeri" listeleri (data/tg_sonuc.bin, data/tg_toptan.bin, tg_liste)
Sayılar data/stok_temizlik.json'a yazılır (sitedeki Sistem durumu gösterir). Claude kullanmaz, ücretsizdir.
"""
import datetime as dt, glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tg_eslestir as tg
import yeni_urun as yu

DATA = tg.DATA


def main():
    o = tg.ozel_anahtar()
    durum = json.load(open(os.path.join(DATA, 'katalog_durum.json')))
    ok_marka = {v['marka'] for v in durum['markalar'].values() if v.get('durum') == 'ok'}
    var = {}
    for f in glob.glob(os.path.join(DATA, 'katalog', '*.bin')):
        try:
            for r in tg.coz(f, o):
                var.setdefault(r['m'], set()).add(yu.norm(r['l']))
        except Exception:
            pass
    kontrol = {m for m in ok_marka if var.get(m)}
    yok = lambda m, l: m in kontrol and l and yu.norm(l) not in var[m]
    say = {'yeni_urun': 0, 'telegram': 0}

    # yeni ürünler
    yp = os.path.join(DATA, 'yeni_urunler.bin')
    if os.path.exists(yp):
        y = tg.coz(yp, o)
        y2 = [r for r in y if not yok(r.get('marka'), r.get('link'))]
        say['yeni_urun'] = len(y) - len(y2)
        if say['yeni_urun']:
            open(yp, 'wb').write(tg.sifrele(y2, o))

    # Telegram eşleşmeleri
    son = tg.sonuclar(o); degisti = False
    for s in son:
        for alan in ('ayni', 'benzer'):
            l = s.get(alan)
            if isinstance(l, list):
                l2 = [m for m in l if not yok(m.get('marka'), m.get('link'))]
                if len(l2) != len(l):
                    say['telegram'] += len(l) - len(l2); s[alan] = l2; degisti = True
    if degisti:
        rows = sorted(son, key=lambda r: r.get('tarih') or '', reverse=True)
        open(os.path.join(DATA, 'tg_sonuc.bin'), 'wb').write(tg.sifrele(rows, o))
        hafif = [{k: r[k] for k in ('tarih', 'toptanci', 'kanal', 'ozet', 'post', 'foto', 'ayni') if k in r} for r in rows if r.get('ayni')]
        open(os.path.join(DATA, 'tg_toptan.bin'), 'wb').write(tg.sifrele(hafif, o))
        tg.liste_yaz(rows, o)

    ms = durum['markalar'].values()
    ozet = {'zaman': dt.datetime.utcnow().replace(microsecond=0).isoformat() + 'Z',
            'stokta': sum(v.get('urun') or 0 for v in ms),
            'cikan': sum(v.get('cikan') or 0 for v in ms), 'stokyok': sum(v.get('stokyok') or 0 for v in ms),
            'aksesuar': sum(v.get('aks') or 0 for v in ms), 'kontrol_edilen': len(kontrol), 'marka': len(durum['markalar']),
            'diger_bolumden_silinen': say}
    json.dump(ozet, open(os.path.join(DATA, 'stok_temizlik.json'), 'w'), ensure_ascii=False)
    print('stok temizliği:', ozet)


if __name__ == '__main__':
    main()
