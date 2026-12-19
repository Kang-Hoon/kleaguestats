"""골키퍼(19970001) 포털 표 머리글 확인용"""
import json, urllib.request
from bs4 import BeautifulSoup
B = 'https://portal.kleague.com/common/search/popUpPlayerDetail.do?playerDetailInfo='
out = {}
for pid in ('19970001', '20010065', '19990095'):
    h = urllib.request.urlopen(urllib.request.Request(B + pid, headers={'User-Agent': 'Mozilla/5.0 (compatible; football-records)', 'Accept-Language': 'ko'}), timeout=30).read().decode('utf-8', 'replace')
    s = BeautifulSoup(h, 'html.parser'); heads = []
    for t in s.find_all('table'):
        rows = [[c.get_text(' ', strip=True) for c in tr.find_all(['th', 'td'])] for tr in t.find_all('tr')]
        if rows and rows[0][:3] == ['시즌', '팀', '대회']: heads = rows[:4]
    out[pid] = heads
import os; os.makedirs('out', exist_ok=True); json.dump(out, open('out/gk_heads.json', 'w', encoding='utf-8'), ensure_ascii=False)
print(json.dumps(out, ensure_ascii=False))
