"""portal.kleague.com 선수 상세 시험: 알려진 ID, 연도별 ID 규칙(연도+4자리) 확인."""
import os, re, json, time, urllib.request
B = 'https://portal.kleague.com/common/search/popUpPlayerDetail.do?playerDetailInfo='
def get(pid):
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(B + str(pid), headers={'User-Agent': 'Mozilla/5.0 (compatible; football-records-probe)', 'Accept-Language': 'ko'}), timeout=30) as r: return r.status, r.read().decode('utf-8', 'replace')
        except Exception as e: err = repr(e); time.sleep(1)
    return 0, err
os.makedirs('out/html', exist_ok=True); res = []
ids = [20190197, 20030029, 20150026] + [int(f'{y}{n:04d}') for y in (2012, 2008, 2000, 1995, 1990, 1985, 1983) for n in (1, 2, 3, 10, 30, 100, 300, 600)]
for pid in ids:
    st, h = get(pid)
    name = re.search(r'(?:class="[^"]*name[^"]*"[^>]*>|<h\d[^>]*>)\s*([^<\s][^<]{0,30})', h)
    e = {'id': pid, 'status': st, 'len': len(h), 'has_birth': bool(re.search(r'\d{4}/\d{2}/\d{2}', h)), 'seasons': sorted(set(re.findall(r'>(19\d\d|20[0-2]\d)<', h)))[:3] if st == 200 else []}
    res.append(e); print(e, flush=True)
    if st == 200 and pid in (20190197, 20030029): open(f'out/html/{pid}.html', 'w', encoding='utf-8').write(h)
    time.sleep(0.2)
json.dump(res, open('out/portal_probe.json', 'w', encoding='utf-8'), ensure_ascii=False)
