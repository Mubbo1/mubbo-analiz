import sys, datetime as dt, json
sys.path.insert(0, 'scripts')
import sikayet as sk
sk.ARACI['on'] = True
out = []
import time
for y in ['/ferell-moda', '/torias-man']:
    time.sleep(15)
    try:
        h = sk.get(sk.SV + y)
        d = sk.oku(y, dt.date.today())
        out.append(f"{y}: uzunluk {len(h)} puan {d['puan']} sikayet {d['sikayet']} kart {len(d['son'])} ilk {d['son'][0] if d['son'] else '-'}")
        if not d['son']:
            import re; out.append('   baş: ' + re.sub(r'\s+', ' ', re.sub(r'<script.*?</script>|<style.*?</style>', '', h, flags=re.S))[:600])
    except Exception as e:
        out.append(f'{y}: HATA {e}')
open('deneme.txt', 'w').write('\n'.join(out))
