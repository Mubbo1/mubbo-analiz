import sys, datetime as dt, json
sys.path.insert(0, 'scripts')
import sikayet as sk
sk.ARACI['on'] = True
out = []
for y in ['/ketench', '/ferell-moda', '/torias-man']:
    try:
        h = sk.get(sk.SV + y)
        d = sk.oku(y, dt.date.today())
        out.append(f"{y}: uzunluk {len(h)} puan {d['puan']} sikayet {d['sikayet']} kart {len(d['son'])} ilk {d['son'][0] if d['son'] else '-'}")
        if not d['son']:
            i = h.find('Complaint_Card_Title'); out.append('   örnek: ' + h[i - 300:i + 500].replace('\n', ' '))
    except Exception as e:
        out.append(f'{y}: HATA {e}')
open('deneme.txt', 'w').write('\n'.join(out))
