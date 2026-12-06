"""Taksit tablolarını bağımsız doğrula: her Ticimax sitesinin canlı taksit API'si (1.000 ve 2.500 TL) + bir ürün sayfasındaki
taksit sekmesi. Sonuç şifreli data/banka_kontrol.bin (rakip verisi açık depoya düz yazılmaz)."""
import sys, json, re, os, html, urllib.request, urllib.parse
sys.path.insert(0, 'scripts')
import tg_eslestir as t, yeni_urun as yu, banka
o = t.ozel_anahtar()
kayit = {x['site']: x for x in t.coz('data/banka.bin', o) if x.get('bankalar')}
out = {}
for site, x in kayit.items():
    r = {'marka': x['marka']}
    kok = 'https://' + (site if site.startswith('www.') else 'www.' + site)
    try:
        son, _ = banka.al(kok); kok = '{0.scheme}://{0.netloc}'.format(urllib.parse.urlsplit(son))
    except Exception as e:
        r['hata'] = str(e)[:60]
    for tutar in (1000, 2500):
        try:
            _, tx = banka.al(f'{kok}/api/bank/GetBankInstallments?Amount={tutar}&MaxInstallment=12&CurrencyCode=TRY', 'application/json')
            j = json.loads(tx)
            r[str(tutar)] = {b['bankName'].strip(): [[i['installment'], i['totalAmount']] for i in b['installments']] for b in j.get('bankInstallments', [])}
        except Exception as e:
            r[str(tutar)] = 'HATA ' + str(e)[:60]
    # ürün sayfası: sitenin müşteriye gösterdiği taksit sekmesi
    try:
        u = next(u for u in sorted(yu.sitemap(site.replace('www.', '')))[:200] if yu.urun_sayfasi(u))
        _, h = banka.al(u)
        r['urun'] = u
        r['urun_fiyat'] = re.findall(r'"productPriceKDVIncluded"\s*:\s*([\d.]+)', h)[:1]
        r['urun_taksit_html'] = [html.unescape(re.sub(r'<[^>]+>', ' ', m)).split()[:40] for m in re.findall(r'(?is)<div[^>]+(?:taksit|installment)[^>]*>(.{0,1500}?)</div>', h)][:3]
        pid = re.findall(r'"productId"\s*:\s*(\d+)', h)[:1]
        r['pid'] = pid
        if pid:
            try:
                _, tx = banka.al(f'{kok}/api/product/GetProductInstallments?productId={pid[0]}', 'application/json')
                r['urun_api'] = tx[:3000]
            except Exception as e:
                r['urun_api'] = 'HATA ' + str(e)[:60]
    except Exception as e:
        r['urun_hata'] = str(e)[:60]
    out[site] = r
open('data/banka_kontrol.bin', 'wb').write(t.sifrele(out, o))
print(len(out), 'site denetlendi')
