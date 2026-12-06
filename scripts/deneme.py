import urllib.request, re
out = []
for hdr in ({'X-Return-Format': 'html'}, {'X-Return-Format': 'html', 'X-Engine': 'browser'}, {}):
    try:
        req = urllib.request.Request('https://r.jina.ai/https://www.sikayetvar.com/ketench', headers=dict({'User-Agent': 'Mozilla/5.0', 'Accept': 'text/html'}, **hdr))
        h = urllib.request.urlopen(req, timeout=90).read().decode('utf-8', 'replace')
        out.append(f"{hdr}: uzunluk {len(h)} | Complaint_Card_Title {h.count('Complaint_Card_Title')} | /100 {'/100' in h} | şikayet< {len(re.findall(r'>[\d.]+ şikayet<', h))} | baş: {re.sub(r'\s+', ' ', h[:200])}")
    except Exception as e:
        out.append(f'{hdr}: HATA {str(e)[:80]}')
open('deneme.txt', 'w').write('\n'.join(out))
