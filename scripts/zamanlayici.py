"""Dışarıdan (cron-job.org) 5 dakikada bir tetiklenir; vakti gelen iş akışlarını başlatır.
GitHub'ın kendi zamanlayıcısı saatlerce geciktiği için. Aynı işi iki kez başlatmaz."""
import json, os, subprocess, datetime as dt
R = os.environ['GITHUB_REPOSITORY']
now = dt.datetime.now(dt.timezone.utc)
# (dosya, tür, değer) — saatler UTC (TR = UTC+3)
ISLER = [
    ('katalog.yml', 'gun', '13:30'), ('reklam-site.yml', 'gun', '15:41'),
    ('sosyal.yml', 'gun', '15:40'), ('tg-eslestir.yml', 'gun', '17:07'),
    ('sabah-ozet.yml', 'gun', '06:00'), ('hafta-rapor.yml', 'pzt', '06:10'),
    ('banka.yml', 'pzt', '12:20'), ('puan.yml', 'gun', '16:20'),
    ('reklam.yml', 'dk', 180), ('telegram.yml', 'dk', 180), ('saglik.yml', 'dk', 360),
    ('yeni-urun.yml', 'dk', 60), ('stok.yml', 'dk', 240), ('tg-takip.yml', 'dk', 15),
]
def son(f):
    o = subprocess.run(['gh', 'api', f'repos/{R}/actions/workflows/{f}/runs?per_page=1',
                        '--jq', '.workflow_runs[0].created_at // ""'], capture_output=True, text=True).stdout.strip()
    return dt.datetime.fromisoformat(o.replace('Z', '+00:00')) if o else None
def tur_kontrol():
  global now
  now = dt.datetime.now(dt.timezone.utc)
  for f, tur, v in ISLER:
      s = son(f)
      if tur == 'dk':
          vakit = s is None or (now - s).total_seconds() >= (v - 4) * 60
      else:
          h, m = map(int, v.split(':'))
          hedef = now.replace(hour=h, minute=m, second=0, microsecond=0)
          if tur == 'pzt':
              hedef -= dt.timedelta(days=now.weekday())
          vakit = now >= hedef and (s is None or s < hedef)
      if vakit:
          r = subprocess.run(['gh', 'api', '-X', 'POST', f'repos/{R}/actions/workflows/{f}/dispatches', '-f', 'ref=main'],
                             capture_output=True, text=True)
          print(f, 'başlatıldı' if r.returncode == 0 else 'HATA ' + r.stderr.strip())

import time, sys
SURE = float(os.environ.get('SURE_DK', '0'))  # 0 = tek tur
bas = time.time()
while True:
    tur_kontrol(); sys.stdout.flush()
    if time.time() - bas + 300 > SURE * 60: break
    time.sleep(300)
